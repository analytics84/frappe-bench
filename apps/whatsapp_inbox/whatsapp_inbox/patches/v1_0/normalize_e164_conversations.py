import frappe

from whatsapp_inbox.api.webhook import normalize_phone_e164, resolve_link


def _priority(conversation):
    return (
        bool(conversation.linked_deal),
        bool(conversation.linked_lead),
        conversation.last_message_at or conversation.modified,
    )


def _first_value(conversations, fieldname):
    return next(
        (
            conversation.get(fieldname)
            for conversation in conversations
            if conversation.get(fieldname)
        ),
        None,
    )


def execute():
    if not frappe.db.exists("DocType", "WA Conversation"):
        return

    conversations = frappe.get_all(
        "WA Conversation",
        fields=[
            "name",
            "contact_phone",
            "linked_lead",
            "linked_deal",
            "last_message_at",
            "status",
            "modified",
        ],
        order_by="modified desc",
        limit_page_length=0,
    )

    groups = {}

    for conversation in conversations:
        canonical_phone = normalize_phone_e164(
            conversation.contact_phone,
        )

        if canonical_phone:
            groups.setdefault(canonical_phone, []).append(conversation)

    for canonical_phone, matching_conversations in groups.items():
        matching_conversations.sort(key=_priority, reverse=True)
        retained = matching_conversations[0]

        for duplicate in matching_conversations[1:]:
            frappe.db.sql(
                """
                UPDATE `tabWA Message`
                SET conversation = %s
                WHERE conversation = %s
                """,
                (retained.name, duplicate.name),
            )
            frappe.delete_doc(
                "WA Conversation",
                duplicate.name,
                ignore_permissions=True,
                force=True,
            )

        unread_count = frappe.db.count(
            "WA Message",
            {
                "conversation": retained.name,
                "direction": "Incoming",
                "read": 0,
            },
        )
        last_message_at = frappe.db.get_value(
            "WA Message",
            {"conversation": retained.name},
            "timestamp",
            order_by="timestamp desc",
        )
        status = (
            "Open"
            if any(
                conversation.status != "Closed"
                for conversation in matching_conversations
            )
            else "Closed"
        )

        frappe.db.set_value(
            "WA Conversation",
            retained.name,
            {
                "contact_phone": canonical_phone,
                "linked_deal": _first_value(
                    matching_conversations,
                    "linked_deal",
                ),
                "linked_lead": _first_value(
                    matching_conversations,
                    "linked_lead",
                ),
                "last_message_at": (
                    last_message_at or retained.last_message_at
                ),
                "status": status,
                "unread_count": unread_count,
            },
            update_modified=False,
        )
        resolve_link(retained.name, canonical_phone)

    frappe.db.sql(
        """
        UPDATE `tabWA Conversation`
        SET contact_phone = NULL
        WHERE contact_phone = ''
        """
    )
    frappe.db.sql(
        """
        UPDATE `tabDocType`
        SET custom = 0
        WHERE name IN ('WA Conversation', 'WA Message')
        """
    )
