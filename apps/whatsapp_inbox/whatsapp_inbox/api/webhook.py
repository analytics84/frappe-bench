import hashlib
import hmac
import json

import frappe
import requests
from werkzeug.wrappers import Response


CRM_LINK_FIELDS = {
    "CRM Lead": "linked_lead",
    "CRM Deal": "linked_deal",
}

CRM_PHONE_FIELDS = (
    "mobile_no",
    "phone",
    "phone_number",
    "contact_phone",
    "contact_mobile",
    "whatsapp_no",
    "whatsapp_number",
)

INBOX_ROLES = {
    "System Manager",
    "Sales Manager",
    "Sales User",
}

INBOX_MANAGER_ROLES = {
    "System Manager",
    "Sales Manager",
}

DEFAULT_GRAPH_API_VERSION = "v26.0"
META_REQUEST_TIMEOUT = 20


def _require_inbox_access(manager_only=False):
    allowed_roles = (
        INBOX_MANAGER_ROLES
        if manager_only
        else INBOX_ROLES
    )

    if not allowed_roles.intersection(frappe.get_roles()):
        frappe.throw(
            "You do not have permission to access the WhatsApp Inbox",
            frappe.PermissionError,
        )


def _meta_configuration():
    return {
        "access_token": frappe.conf.get("wa_access_token"),
        "phone_number_id": frappe.conf.get("wa_phone_number_id"),
        "graph_version": (
            frappe.conf.get("wa_graph_api_version")
            or frappe.conf.get("wa_graph_version")
            or DEFAULT_GRAPH_API_VERSION
        ),
    }


def _meta_api_url(graph_version, path):
    return f"https://graph.facebook.com/{graph_version}/{path.lstrip('/')}"


def _meta_failure_payload(response_data=None, status_code=None, fallback=None):
    response_data = response_data if isinstance(response_data, dict) else {}
    meta_error = response_data.get("error") or {}
    provider_code = meta_error.get("code")
    provider_subcode = meta_error.get("error_subcode")
    provider_message = (
        meta_error.get("error_user_msg")
        or meta_error.get("message")
        or fallback
        or "Meta WhatsApp API rejected the request."
    )

    error_type = "provider"
    retryable = False
    message = provider_message

    if provider_code == 190:
        error_type = "authentication"
        message = (
            "WhatsApp authentication has expired. "
            "Ask a System Manager to update the Meta access token."
        )
    elif provider_code in {4, 17, 32, 130429} or status_code == 429:
        error_type = "rate_limit"
        retryable = True
        message = "Meta is rate-limiting WhatsApp requests. Please try again shortly."
    elif provider_code == 131030:
        error_type = "recipient"
        message = (
            "This recipient is not allowed for the configured Meta test number. "
            "Add the number to the test-recipient list or use the production number."
        )
    elif provider_code == 131047:
        error_type = "template_required"
        message = (
            "The 24-hour customer-service window is closed. "
            "Send an approved WhatsApp template to restart the conversation."
        )
    elif provider_code in {131000, 131016} or (status_code and status_code >= 500):
        error_type = "provider"
        retryable = True
        message = "Meta WhatsApp is temporarily unavailable. Please try again."

    return {
        "status": "failed",
        "error_type": error_type,
        "message": message,
        "retryable": retryable,
        "provider_code": provider_code,
        "provider_subcode": provider_subcode,
    }


def _webhook_signature_is_valid(raw_data):
    app_secret = (
        frappe.conf.get("wa_app_secret")
        or frappe.conf.get("wa_webhook_secret")
    )

    if not app_secret:
        return True

    supplied_signature = frappe.request.headers.get("X-Hub-Signature-256", "")
    expected_signature = "sha256=" + hmac.new(
        str(app_secret).encode(),
        raw_data.encode(),
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(supplied_signature, expected_signature)


def _incoming_message_events(data):
    events = []

    for entry in data.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            contact_names = {
                str(contact.get("wa_id") or ""): (
                    (contact.get("profile") or {}).get("name") or ""
                ).strip()
                for contact in value.get("contacts") or []
            }

            for message in value.get("messages") or []:
                message_type = message.get("type", "unknown")
                text = (
                    message.get("text", {}).get("body")
                    if message_type == "text"
                    else f"[Unsupported message type: {message_type}]"
                )
                events.append(
                    {
                        "phone": message.get("from"),
                        "contact_name": contact_names.get(
                            str(message.get("from") or ""),
                            "",
                        ),
                        "text": text,
                        "wa_message_id": message.get("id"),
                    }
                )

    if events:
        return events

    raw_text = data.get("text")
    profile = data.get("profile")

    if not isinstance(profile, dict):
        profile = {}

    return [
        {
            "phone": data.get("from") or data.get("contact_phone"),
            "contact_name": (
                data.get("contact_name")
                or profile.get("name")
                or ""
            ),
            "text": (
                raw_text.get("body")
                if isinstance(raw_text, dict)
                else raw_text
            ),
            "wa_message_id": data.get("id") or data.get("wa_message_id"),
        }
    ]


def normalize_phone_e164(phone, default_country_code=None):
    """Return one canonical E.164 value for storage and comparison."""
    digits = "".join(
        character
        for character in str(phone or "")
        if character.isdigit()
    )

    if not digits:
        return ""

    if digits.startswith("00"):
        digits = digits[2:]

    if default_country_code is None:
        default_country_code = frappe.conf.get(
            "wa_default_country_code",
            "91",
        )

    country_code = "".join(
        character
        for character in str(default_country_code or "91")
        if character.isdigit()
    )

    if len(digits) == 10:
        digits = country_code + digits
    elif digits.startswith("0") and len(digits) == 11:
        digits = country_code + digits[1:]

    if not digits or len(digits) > 15:
        return ""

    return f"+{digits}"


def normalize_phone(phone):
    """Backward-compatible alias for canonical E.164 normalization."""
    return normalize_phone_e164(phone)


def format_whatsapp_phone(phone):
    """Return the digits-only recipient value expected by Meta."""
    return normalize_phone_e164(phone).removeprefix("+")


def _available_crm_phone_fields(doctype):
    meta = frappe.get_meta(doctype)
    return [
        fieldname
        for fieldname in CRM_PHONE_FIELDS
        if meta.has_field(fieldname)
    ]


def _find_crm_record_by_phone(doctype, phone):
    canonical_phone = normalize_phone_e164(phone)

    if not canonical_phone:
        return None

    phone_fields = _available_crm_phone_fields(doctype)

    if not phone_fields:
        return None

    records = frappe.get_all(
        doctype,
        fields=["name", *phone_fields],
        order_by="modified desc",
        limit_page_length=0,
    )

    for record in records:
        if any(
            normalize_phone_e164(record.get(fieldname))
            == canonical_phone
            for fieldname in phone_fields
        ):
            return record.name

    return None


def _find_conversation_by_phone(phone):
    canonical_phone = normalize_phone_e164(phone)

    if not canonical_phone:
        return None

    conversations = frappe.get_all(
        "WA Conversation",
        fields=[
            "name",
            "contact_phone",
            "linked_lead",
            "linked_deal",
            "unread_count",
            "modified",
        ],
        order_by="modified desc",
        limit_page_length=0,
    )

    for conversation in conversations:
        if (
            normalize_phone_e164(conversation.contact_phone)
            == canonical_phone
        ):
            return conversation

    return None


def resolve_link(conversation_name, phone):
    """Link a conversation using Deal-first CRM matching priority."""
    canonical_phone = normalize_phone_e164(phone)

    if not canonical_phone:
        return {}

    existing_links = frappe.db.get_value(
        "WA Conversation",
        conversation_name,
        ["linked_lead", "linked_deal"],
        as_dict=True,
    )

    if not existing_links:
        return {}

    if (
        existing_links.linked_deal
        and frappe.db.exists("CRM Deal", existing_links.linked_deal)
    ):
        return {"linked_deal": existing_links.linked_deal}

    matching_deal = _find_crm_record_by_phone(
        "CRM Deal",
        canonical_phone,
    )

    if matching_deal:
        updates = {"linked_deal": matching_deal}
    elif (
        existing_links.linked_lead
        and frappe.db.exists("CRM Lead", existing_links.linked_lead)
    ):
        return {"linked_lead": existing_links.linked_lead}
    else:
        matching_lead = _find_crm_record_by_phone(
            "CRM Lead",
            canonical_phone,
        )
        updates = (
            {"linked_lead": matching_lead}
            if matching_lead
            else {}
        )

    if existing_links.linked_deal and not frappe.db.exists(
        "CRM Deal",
        existing_links.linked_deal,
    ):
        updates["linked_deal"] = None

    if existing_links.linked_lead and not frappe.db.exists(
        "CRM Lead",
        existing_links.linked_lead,
    ):
        updates["linked_lead"] = None

    if updates:
        frappe.db.set_value(
            "WA Conversation",
            conversation_name,
            updates,
        )

    return updates


def _automatic_deal_creation_enabled():
    configured_value = frappe.conf.get("wa_auto_create_deals", True)

    if isinstance(configured_value, str):
        return configured_value.strip().lower() not in {
            "0",
            "false",
            "no",
            "off",
        }

    return bool(configured_value)


def _automatic_deal_owner():
    configured_owner = (
        frappe.conf.get("wa_default_deal_owner")
        or "Administrator"
    )

    if frappe.db.exists(
        "User",
        {"name": configured_owner, "enabled": 1},
    ):
        return configured_owner

    return "Administrator"


def _create_deal_for_unmatched_phone(
    conversation_name,
    phone,
    contact_name=None,
):
    if not _automatic_deal_creation_enabled():
        return {}

    matching_deal = _find_crm_record_by_phone("CRM Deal", phone)

    if matching_deal:
        frappe.db.set_value(
            "WA Conversation",
            conversation_name,
            "linked_deal",
            matching_deal,
        )
        return {"linked_deal": matching_deal}

    matching_lead = _find_crm_record_by_phone("CRM Lead", phone)

    if matching_lead:
        frappe.db.set_value(
            "WA Conversation",
            conversation_name,
            "linked_lead",
            matching_lead,
        )
        return {"linked_lead": matching_lead}

    from crm.fcrm.doctype.crm_deal.crm_deal import create_deal

    display_name = (contact_name or "").strip() or f"WhatsApp {phone}"
    values = {
        "first_name": display_name,
        "mobile_no": phone,
        "deal_owner": _automatic_deal_owner(),
    }

    if frappe.db.exists("CRM Lead Source", "WhatsApp"):
        values["source"] = "WhatsApp"

    deal_name = create_deal(values)
    frappe.db.set_value(
        "WA Conversation",
        conversation_name,
        {
            "linked_deal": deal_name,
            "linked_lead": None,
        },
    )
    return {"linked_deal": deal_name}


def _store_incoming_event(event):
    phone = normalize_phone_e164(event.get("phone"))
    wa_message_id = event.get("wa_message_id")

    if not phone:
        return None

    if wa_message_id and frappe.db.exists(
        "WA Message",
        {"wa_message_id": wa_message_id},
    ):
        return None

    matching_conversation = _find_conversation_by_phone(phone)
    conversation = matching_conversation.name if matching_conversation else None
    is_new = False

    if not conversation:
        conversation_doc = frappe.get_doc(
            {
                "doctype": "WA Conversation",
                "contact_phone": phone,
                "status": "Open",
                "unread_count": 0,
            }
        ).insert(ignore_permissions=True)
        conversation = conversation_doc.name
        is_new = True
    elif matching_conversation.contact_phone != phone:
        frappe.db.set_value(
            "WA Conversation",
            conversation,
            "contact_phone",
            phone,
            update_modified=False,
        )

    now = frappe.utils.now()

    frappe.get_doc(
        {
            "doctype": "WA Message",
            "conversation": conversation,
            "direction": "Incoming",
            "message_text": event.get("text") or "",
            "timestamp": now,
            "wa_message_id": wa_message_id,
            "read": 0,
        }
    ).insert(ignore_permissions=True)

    unread_count = frappe.db.count(
        "WA Message",
        {
            "conversation": conversation,
            "direction": "Incoming",
            "read": 0,
        },
    )

    frappe.db.set_value(
        "WA Conversation",
        conversation,
        {
            "last_message_at": now,
            "unread_count": unread_count,
        },
    )

    existing_links = frappe.db.get_value(
        "WA Conversation",
        conversation,
        ["linked_lead", "linked_deal"],
        as_dict=True,
    )

    if is_new or not (
        existing_links
        and (existing_links.linked_lead or existing_links.linked_deal)
    ):
        resolved_links = resolve_link(conversation, phone)

        if not (
            resolved_links.get("linked_lead")
            or resolved_links.get("linked_deal")
        ):
            save_point = "wa_automatic_deal_creation"
            frappe.db.savepoint(save_point)

            try:
                _create_deal_for_unmatched_phone(
                    conversation,
                    phone,
                    event.get("contact_name"),
                )
            except Exception:
                frappe.db.rollback(save_point=save_point)
                frappe.log_error(
                    message=frappe.get_traceback(),
                    title="WA Automatic Deal Creation Error",
                )
            else:
                frappe.db.release_savepoint(save_point)

    return conversation


@frappe.whitelist(allow_guest=True)
def receive_message():
    """Handle Meta webhook verification and incoming WhatsApp events."""

    if frappe.request.method == "GET":
        args = frappe.request.args
        mode = args.get("hub.mode") or args.get("hub_mode")
        token = args.get("hub.verify_token") or args.get("hub_verify_token")
        challenge = args.get("hub.challenge") or args.get("hub_challenge")
        verify_token = frappe.conf.get("wa_verify_token")

        if verify_token and mode == "subscribe" and token == verify_token:
            return Response(challenge or "", status=200, mimetype="text/plain")

        return Response("Verification failed", status=403, mimetype="text/plain")

    raw_data = frappe.request.get_data(as_text=True)

    if not _webhook_signature_is_valid(raw_data):
        return Response("Invalid webhook signature", status=403, mimetype="text/plain")

    try:
        data = json.loads(raw_data) if raw_data else {}
    except (ValueError, TypeError):
        data = {}

    conversations = []
    processed = 0

    for event in _incoming_message_events(data):
        conversation = _store_incoming_event(event)

        if conversation:
            processed += 1

            if conversation not in conversations:
                conversations.append(conversation)

    return {
        "status": "ok",
        "conversation": conversations[0] if conversations else None,
        "conversations": conversations,
        "processed": processed,
    }


@frappe.whitelist()
def get_whatsapp_configuration_status():
    """Return a safe provider-health summary without exposing credentials."""
    _require_inbox_access()
    config = _meta_configuration()
    missing = [
        label
        for key, label in (
            ("access_token", "access token"),
            ("phone_number_id", "Phone Number ID"),
        )
        if not config.get(key)
    ]

    if missing:
        return {
            "status": "missing_configuration",
            "ready": False,
            "message": "WhatsApp is missing: " + ", ".join(missing) + ".",
            "signature_verification": bool(
                frappe.conf.get("wa_app_secret")
                or frappe.conf.get("wa_webhook_secret")
            ),
        }

    try:
        response = requests.get(
            _meta_api_url(config["graph_version"], config["phone_number_id"]),
            headers={"Authorization": f"Bearer {config['access_token']}"},
            params={
                "fields": "id,display_phone_number,verified_name,quality_rating",
            },
            timeout=META_REQUEST_TIMEOUT,
        )
    except requests.exceptions.Timeout:
        return {
            "status": "network_error",
            "ready": False,
            "retryable": True,
            "message": "Meta configuration check timed out. Please try again.",
        }
    except requests.exceptions.RequestException:
        return {
            "status": "network_error",
            "ready": False,
            "retryable": True,
            "message": "Could not connect to Meta WhatsApp. Please try again.",
        }

    try:
        response_data = response.json()
    except ValueError:
        response_data = {}

    if not response.ok:
        failure = _meta_failure_payload(
            response_data,
            response.status_code,
        )
        return {
            **failure,
            "ready": False,
            "signature_verification": bool(
                frappe.conf.get("wa_app_secret")
                or frappe.conf.get("wa_webhook_secret")
            ),
        }

    return {
        "status": "ready",
        "ready": True,
        "verified_name": response_data.get("verified_name"),
        "display_phone_number": response_data.get("display_phone_number"),
        "quality_rating": response_data.get("quality_rating"),
        "signature_verification": bool(
            frappe.conf.get("wa_app_secret")
            or frappe.conf.get("wa_webhook_secret")
        ),
        "message": "WhatsApp is connected to Meta.",
    }


@frappe.whitelist()
def send_message(conversation, message_text):
    """Send a WhatsApp text message and store it after Meta accepts it."""
    _require_inbox_access()

    message_text = (message_text or "").strip()

    if not message_text:
        frappe.throw("Message cannot be empty.")

    conversation_doc = frappe.get_doc(
        "WA Conversation",
        conversation,
    )

    canonical_phone = normalize_phone_e164(
        conversation_doc.contact_phone,
    )
    phone = format_whatsapp_phone(canonical_phone)

    if not canonical_phone or len(phone) < 8:
        frappe.throw(
            "Invalid WhatsApp number. Use E.164 format, "
            "for example +917869571357."
        )

    config = _meta_configuration()

    if not config["access_token"] or not config["phone_number_id"]:
        return {
            "status": "failed",
            "error_type": "configuration",
            "message": (
                "WhatsApp is not configured. Ask a System Manager to add "
                "the Meta access token and Phone Number ID."
            ),
            "retryable": False,
        }

    url = _meta_api_url(
        config["graph_version"],
        f"{config['phone_number_id']}/messages",
    )

    headers = {
        "Authorization": f"Bearer {config['access_token']}",
        "Content-Type": "application/json",
    }

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": phone,
        "type": "text",
        "text": {
            "preview_url": False,
            "body": message_text,
        },
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=META_REQUEST_TIMEOUT,
        )
    except requests.exceptions.Timeout:
        return {
            "status": "failed",
            "error_type": "network",
            "message": "WhatsApp request timed out. Please try again.",
            "retryable": True,
        }
    except requests.exceptions.RequestException:
        frappe.log_error(
            message=frappe.get_traceback(),
            title="WA Network Error",
        )
        return {
            "status": "failed",
            "error_type": "network",
            "message": "Could not connect to Meta WhatsApp. Please try again.",
            "retryable": True,
        }

    try:
        response_data = response.json()
    except ValueError:
        response_data = {
            "raw_response": response.text,
        }

    if not response.ok:
        frappe.log_error(
            message=json.dumps(
                {
                    "status_code": response.status_code,
                    "recipient": phone,
                    "response": response_data,
                },
                indent=2,
                default=str,
            ),
            title="WA Send Error",
        )
        return _meta_failure_payload(
            response_data,
            response.status_code,
            fallback=response.text,
        )

    messages = response_data.get("messages") or []

    wa_message_id = (
        messages[0].get("id")
        if messages
        else None
    )

    now = frappe.utils.now()

    frappe.get_doc(
        {
            "doctype": "WA Message",
            "conversation": conversation,
            "direction": "Outgoing",
            "message_text": message_text,
            "timestamp": now,
            "wa_message_id": wa_message_id,
            "read": 1,
        }
    ).insert(ignore_permissions=True)

    frappe.db.set_value(
        "WA Conversation",
        conversation,
        {
            "contact_phone": canonical_phone,
            "last_message_at": now,
        },
    )

    return {
        "status": "sent",
        "wa_message_id": wa_message_id,
    }


@frappe.whitelist()
def list_messages(conversation, limit_page_length=500):
    """Return messages for one accessible inbox conversation."""
    _require_inbox_access()

    if not frappe.db.exists("WA Conversation", conversation):
        frappe.throw("Conversation not found.")

    try:
        page_length = int(limit_page_length or 500)
    except (TypeError, ValueError):
        page_length = 500

    page_length = max(1, min(page_length, 1000))

    return frappe.get_all(
        "WA Message",
        filters={"conversation": conversation},
        fields=[
            "name",
            "direction",
            "message_text",
            "timestamp",
            "wa_message_id",
        ],
        order_by="timestamp asc",
        limit_page_length=page_length,
    )


@frappe.whitelist()
def mark_as_read(conversation):
    """Mark all incoming messages as read."""
    _require_inbox_access()

    if not frappe.db.exists("WA Conversation", conversation):
        frappe.throw("Conversation not found.")

    frappe.db.sql(
        """
        UPDATE `tabWA Message`
        SET `read` = 1
        WHERE conversation = %s
          AND direction = 'Incoming'
          AND `read` = 0
        """,
        (conversation,),
    )

    frappe.db.set_value(
        "WA Conversation",
        conversation,
        "unread_count",
        0,
    )

    return {
        "status": "ok",
    }


@frappe.whitelist()
def get_conversation_context(conversation):
    """Return linked CRM Lead and Deal information."""
    _require_inbox_access()

    conversation_data = frappe.db.get_value(
        "WA Conversation",
        conversation,
        ["linked_lead", "linked_deal"],
        as_dict=True,
    )

    if not conversation_data:
        return {}

    result = {
        "linked_lead": conversation_data.linked_lead,
        "linked_deal": conversation_data.linked_deal,
    }

    if conversation_data.linked_lead:
        lead = frappe.db.get_value(
            "CRM Lead",
            conversation_data.linked_lead,
            ["lead_name", "status"],
            as_dict=True,
        )

        if lead:
            result["lead_name"] = lead.lead_name
            result["lead_status"] = lead.status

    if conversation_data.linked_deal:
        deal = frappe.db.get_value(
            "CRM Deal",
            conversation_data.linked_deal,
            ["organization", "lead_name", "first_name", "status"],
            as_dict=True,
        )

        if deal:
            result["deal_name"] = (
                deal.organization
                or deal.lead_name
                or deal.first_name
                or conversation_data.linked_deal
            )
            result["deal_status"] = deal.status

    return result


@frappe.whitelist()
def list_conversations_with_context(
    filters=None,
    search=None,
    limit_page_length=200,
):
    """Return WA Conversations with linked Lead/Deal names joined in."""
    _require_inbox_access()

    conversations = frappe.get_all(
        "WA Conversation",
        fields=[
            "name",
            "contact_phone",
            "unread_count",
            "last_message_at",
            "status",
            "linked_lead",
            "linked_deal",
        ],
        order_by="last_message_at desc",
        limit_page_length=limit_page_length,
    )

    lead_names = frappe.get_all(
        "CRM Lead",
        fields=["name", "lead_name"],
    )

    deal_names = frappe.get_all(
        "CRM Deal",
        fields=["name", "organization", "lead_name", "first_name"],
    )

    lead_map = {lead.name: lead.lead_name for lead in lead_names}
    deal_map = {
        deal.name: (
            deal.organization
            or deal.lead_name
            or deal.first_name
            or deal.name
        )
        for deal in deal_names
    }

    for conversation in conversations:
        conversation["lead_name"] = (
            lead_map.get(conversation.get("linked_lead"))
            if conversation.get("linked_lead")
            else None
        )
        conversation["deal_name"] = (
            deal_map.get(conversation.get("linked_deal"))
            if conversation.get("linked_deal")
            else None
        )

    if search:
        query = search.strip().lower()

        def matches(conversation):
            fields_to_check = [
                conversation.get("contact_phone"),
                conversation.get("lead_name"),
                conversation.get("deal_name"),
                conversation.get("status"),
            ]
            return any(
                query in str(value or "").lower()
                for value in fields_to_check
            )

        conversations = [c for c in conversations if matches(c)]

    return conversations


@frappe.whitelist()
def set_conversation_status(conversation, status):
    """Open or close a conversation."""
    _require_inbox_access()
    if status not in {"Open", "Closed"}:
        frappe.throw("Invalid conversation status.")

    if not frappe.db.exists("WA Conversation", conversation):
        frappe.throw("Conversation not found.")

    frappe.db.set_value(
        "WA Conversation",
        conversation,
        "status",
        status,
    )
    return {"status": "ok", "conversation_status": status}


@frappe.whitelist()
def unlink_conversation(conversation):
    """Remove Lead and Deal links from a conversation."""
    _require_inbox_access()
    if not frappe.db.exists("WA Conversation", conversation):
        frappe.throw("Conversation not found.")

    frappe.db.set_value(
        "WA Conversation",
        conversation,
        {
            "linked_lead": None,
            "linked_deal": None,
        },
    )
    return {"status": "ok"}


@frappe.whitelist()
def link_conversation(conversation, link_doctype, docname):
    """Link a conversation to a Lead or Deal using Deal-first context."""
    _require_inbox_access()
    if link_doctype not in CRM_LINK_FIELDS:
        frappe.throw("Only CRM Lead and CRM Deal are supported")

    if not frappe.db.exists("WA Conversation", conversation):
        frappe.throw("Conversation not found.")

    crm_doc = frappe.get_doc(link_doctype, docname)

    if not frappe.has_permission(
        link_doctype,
        ptype="read",
        doc=crm_doc,
    ):
        frappe.throw("You do not have permission to access this record")

    updates = {
        CRM_LINK_FIELDS[link_doctype]: docname,
    }

    if link_doctype == "CRM Lead":
        updates["linked_deal"] = None

    frappe.db.set_value(
        "WA Conversation",
        conversation,
        updates,
    )
    return {
        "status": "ok",
        "conversation": conversation,
        "link_doctype": link_doctype,
        "docname": docname,
    }


@frappe.whitelist()
def create_crm_record_from_conversation(
    conversation,
    link_doctype,
    display_name,
    organization=None,
):
    """Create or reuse a CRM Lead/Deal for an inbox phone and link it."""
    _require_inbox_access()

    if link_doctype not in CRM_LINK_FIELDS:
        frappe.throw("Only CRM Lead and CRM Deal are supported")

    if not frappe.has_permission(link_doctype, ptype="create"):
        frappe.throw(
            "You do not have permission to create this CRM record",
            frappe.PermissionError,
        )

    display_name = (display_name or "").strip()
    organization = (organization or "").strip()

    if not display_name:
        frappe.throw("Contact name is required.")

    conversation_data = frappe.db.get_value(
        "WA Conversation",
        conversation,
        ["contact_phone", "linked_lead", "linked_deal"],
        as_dict=True,
    )

    if not conversation_data:
        frappe.throw("Conversation not found.")

    phone = normalize_phone_e164(conversation_data.contact_phone)

    if not phone:
        frappe.throw("The conversation phone number is invalid.")

    existing_record = _find_crm_record_by_phone(link_doctype, phone)
    created = False

    if existing_record:
        docname = existing_record
    elif link_doctype == "CRM Lead":
        values = {
            "doctype": "CRM Lead",
            "first_name": display_name,
            "mobile_no": phone,
            "lead_owner": frappe.session.user,
        }

        if organization:
            values["organization"] = organization

        if frappe.db.exists("CRM Lead Source", "WhatsApp"):
            values["source"] = "WhatsApp"

        docname = frappe.get_doc(values).insert().name
        created = True
    else:
        from crm.fcrm.doctype.crm_deal.crm_deal import create_deal

        values = {
            "first_name": display_name,
            "mobile_no": phone,
            "deal_owner": frappe.session.user,
        }

        if organization:
            values["organization_name"] = organization

        if frappe.db.exists("CRM Lead Source", "WhatsApp"):
            values["source"] = "WhatsApp"

        docname = create_deal(values)
        created = True

    link_conversation(conversation, link_doctype, docname)
    route = (
        f"/crm/deals/{docname}"
        if link_doctype == "CRM Deal"
        else f"/crm/leads/{docname}"
    )

    return {
        "status": "ok",
        "created": created,
        "conversation": conversation,
        "link_doctype": link_doctype,
        "docname": docname,
        "route": route,
    }


@frappe.whitelist()
def delete_conversation(conversation):
    """Delete a conversation and all its messages."""
    _require_inbox_access(manager_only=True)
    if not frappe.db.exists("WA Conversation", conversation):
        frappe.throw("Conversation not found.")

    frappe.db.delete(
        "WA Message",
        {"conversation": conversation},
    )

    frappe.delete_doc(
        "WA Conversation",
        conversation,
        ignore_permissions=True,
        force=True,
    )

    return {"status": "deleted"}


@frappe.whitelist()
def mark_all_as_read():
    """Mark all incoming WhatsApp messages as read."""
    _require_inbox_access()
    frappe.db.sql(
        """
        UPDATE `tabWA Message`
        SET `read` = 1
        WHERE direction = 'Incoming'
          AND `read` = 0
        """
    )

    frappe.db.sql(
        """
        UPDATE `tabWA Conversation`
        SET unread_count = 0
        WHERE unread_count > 0
        """
    )

    return {"status": "ok"}


# =========================================================
# CRM LEAD / DEAL -> WHATSAPP CONVERSATION LINKING
# (called from crm_whatsapp_buttons.js on Lead/Deal pages)
# =========================================================

def _crm_phone_value(doc):
    """Return the first valid canonical phone from a CRM document."""
    for fieldname in CRM_PHONE_FIELDS:
        value = getattr(doc, fieldname, None)
        canonical_phone = normalize_phone_e164(value)

        if canonical_phone:
            return canonical_phone

    return None


@frappe.whitelist()
def find_or_create_crm_conversation(doctype, docname):
    """Find a WhatsApp conversation for a CRM Lead or CRM Deal."""
    _require_inbox_access()
    if doctype not in CRM_LINK_FIELDS:
        frappe.throw("Only CRM Lead and CRM Deal are supported")

    doc = frappe.get_doc(doctype, docname)

    if not frappe.has_permission(
        doctype,
        ptype="read",
        doc=doc,
    ):
        frappe.throw("You do not have permission to access this record")

    raw_phone = _crm_phone_value(doc)

    if not raw_phone:
        frappe.throw(
            f"No mobile or phone number is available on {doctype} {docname}"
        )

    phone = normalize_phone_e164(raw_phone)

    if not phone:
        frappe.throw("The CRM phone number is invalid")

    matching_conversation = _find_conversation_by_phone(phone)

    created = False

    if matching_conversation:
        conversation_name = matching_conversation.name
    else:
        conversation_doc = frappe.get_doc(
            {
                "doctype": "WA Conversation",
                "contact_phone": phone,
                "status": "Open",
                "unread_count": 0,
            }
        ).insert(ignore_permissions=True)

        conversation_name = conversation_doc.name
        created = True

    link_field = CRM_LINK_FIELDS[doctype]

    frappe.db.set_value(
        "WA Conversation",
        conversation_name,
        {
            "contact_phone": phone,
            link_field: docname,
        },
        update_modified=True,
    )

    unread_count = (
        frappe.db.get_value(
            "WA Conversation",
            conversation_name,
            "unread_count",
        )
        or 0
    )

    return {
        "status": "ok",
        "conversation": conversation_name,
        "phone": phone,
        "doctype": doctype,
        "docname": docname,
        "created": created,
        "unread_count": unread_count,
        "inbox_url": (
            "/app/wa-inbox?conversation="
            + conversation_name
        ),
    }


@frappe.whitelist()
def get_crm_whatsapp_status(doctype, docname):
    """Return the existing WhatsApp conversation and unread count."""
    _require_inbox_access()
    if doctype not in CRM_LINK_FIELDS:
        return {}

    doc = frappe.get_doc(doctype, docname)

    if not frappe.has_permission(
        doctype,
        ptype="read",
        doc=doc,
    ):
        frappe.throw("You do not have permission to access this record")

    link_field = CRM_LINK_FIELDS[doctype]

    conversation = frappe.db.get_value(
        "WA Conversation",
        {link_field: docname},
        ["name", "unread_count", "contact_phone"],
        as_dict=True,
    )

    if not conversation:
        phone = _crm_phone_value(doc)
        conversation = _find_conversation_by_phone(phone)

    if not conversation:
        return {
            "exists": False,
            "unread_count": 0,
        }

    return {
        "exists": True,
        "conversation": conversation.name,
        "unread_count": conversation.unread_count or 0,
        "contact_phone": conversation.contact_phone,
        "inbox_url": (
            "/app/wa-inbox?conversation="
            + conversation.name
        ),
    }
