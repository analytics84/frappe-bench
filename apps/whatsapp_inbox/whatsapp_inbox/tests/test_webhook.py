import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase

from whatsapp_inbox.api import webhook


class TestPhoneNormalization(FrappeTestCase):
	def test_indian_phone_variants_share_one_e164_value(self):
		for phone in (
			"9876543210",
			"09876543210",
			"919876543210",
			"+919876543210",
		):
			self.assertEqual(
				webhook.normalize_phone_e164(phone, "91"),
				"+919876543210",
			)

	def test_invalid_phone_is_rejected(self):
		self.assertEqual(webhook.normalize_phone_e164("not-a-phone"), "")
		self.assertEqual(webhook.normalize_phone_e164("+1234567890123456"), "")


class TestMetaResponses(FrappeTestCase):
	def test_authentication_error_is_actionable(self):
		result = webhook._meta_failure_payload(
			{
				"error": {
					"message": "Authentication Error",
					"code": 190,
				}
			},
			401,
		)

		self.assertEqual(result["status"], "failed")
		self.assertEqual(result["error_type"], "authentication")
		self.assertFalse(result["retryable"])
		self.assertIn("access token", result["message"])

	def test_rate_limit_error_is_retryable(self):
		result = webhook._meta_failure_payload(
			{"error": {"code": 130429}},
			429,
		)

		self.assertEqual(result["error_type"], "rate_limit")
		self.assertTrue(result["retryable"])

	@patch("whatsapp_inbox.api.webhook._require_inbox_access")
	@patch("whatsapp_inbox.api.webhook.requests.get")
	def test_configuration_status_reports_ready(self, mock_get, _mock_access):
		response = MagicMock()
		response.ok = True
		response.json.return_value = {
			"id": "123",
			"display_phone_number": "+1 555 0100",
			"verified_name": "Optiblack Test",
			"quality_rating": "GREEN",
		}
		mock_get.return_value = response

		with patch.object(
			webhook.frappe,
			"conf",
			frappe._dict(
				wa_access_token="test-token",
				wa_phone_number_id="123",
			),
		):
			result = webhook.get_whatsapp_configuration_status()

		self.assertTrue(result["ready"])
		self.assertEqual(result["status"], "ready")
		self.assertEqual(result["verified_name"], "Optiblack Test")

	@patch("whatsapp_inbox.api.webhook._require_inbox_access")
	@patch("whatsapp_inbox.api.webhook.requests.post")
	def test_send_auth_failure_returns_without_storing(self, mock_post, _mock_access):
		response = MagicMock()
		response.ok = False
		response.status_code = 401
		response.text = "Authentication Error"
		response.json.return_value = {
			"error": {
				"message": "Authentication Error",
				"code": 190,
			}
		}
		mock_post.return_value = response

		conversation_doc = SimpleNamespace(contact_phone="+919876543210")

		with (
			patch.object(
				webhook.frappe,
				"conf",
				frappe._dict(
					wa_access_token="expired-token",
					wa_phone_number_id="123",
				),
			),
			patch.object(
				webhook.frappe,
				"get_doc",
				return_value=conversation_doc,
			) as mock_get_doc,
			patch.object(webhook.frappe, "log_error"),
		):
			result = webhook.send_message("conversation", "hello")

		self.assertEqual(result["error_type"], "authentication")
		mock_get_doc.assert_called_once_with("WA Conversation", "conversation")


class TestIncomingWebhookParsing(FrappeTestCase):
	def test_all_messages_in_meta_batch_are_extracted(self):
		data = {
			"entry": [
				{
					"changes": [
						{
							"value": {
								"contacts": [
									{
										"wa_id": "919876543210",
										"profile": {"name": "Optiblack Customer"},
									}
								],
								"messages": [
									{
										"from": "919876543210",
										"id": "wamid.1",
										"type": "text",
										"text": {"body": "first"},
									},
									{
										"from": "919876543210",
										"id": "wamid.2",
										"type": "image",
									},
								]
							}
						}
					]
				}
			]
		}

		events = webhook._incoming_message_events(data)

		self.assertEqual(len(events), 2)
		self.assertEqual(events[0]["contact_name"], "Optiblack Customer")
		self.assertEqual(events[0]["text"], "first")
		self.assertEqual(events[1]["text"], "[Unsupported message type: image]")

	def test_webhook_signature_validation(self):
		request = SimpleNamespace(
			headers={
				"X-Hub-Signature-256": (
					"sha256=b82fcb791acec57859b989b430a82648"
					"8ce2e479fdf92326bd0a2e8375a42ba4"
				)
			}
		)

		with (
			patch.object(
				webhook.frappe,
				"conf",
				frappe._dict(wa_app_secret="secret"),
			),
			patch.object(webhook.frappe, "request", request),
		):
			self.assertTrue(webhook._webhook_signature_is_valid("payload"))
			request.headers["X-Hub-Signature-256"] = "sha256=invalid"
			self.assertFalse(webhook._webhook_signature_is_valid("payload"))

	def test_receive_message_stores_every_message_in_batch(self):
		phone = "15550001999"
		payload = {
			"entry": [
				{
					"changes": [
						{
							"value": {
								"messages": [
									{
										"from": phone,
										"id": "wamid.batch-1",
										"type": "text",
										"text": {"body": "first"},
									},
									{
										"from": phone,
										"id": "wamid.batch-2",
										"type": "text",
										"text": {"body": "second"},
									},
								]
							}
						}
					]
				}
			]
		}
		request = SimpleNamespace(
			method="POST",
			headers={},
			get_data=lambda as_text: json.dumps(payload),
		)

		with (
			patch.object(webhook.frappe, "request", request),
			patch.object(webhook.frappe, "conf", frappe._dict()),
		):
			result = webhook.receive_message()

		self.assertEqual(result["processed"], 2)
		self.assertEqual(
			frappe.db.count(
				"WA Message",
				{"wa_message_id": ["in", ["wamid.batch-1", "wamid.batch-2"]]},
			),
			2,
		)
		frappe.db.rollback()


class TestCrmConversationActions(FrappeTestCase):
	def test_unmatched_incoming_phone_creates_one_deal_automatically(self):
		original_user = frappe.session.user
		phone = "+15550003991"

		try:
			frappe.set_user("Guest")
			conversation = webhook._store_incoming_event(
				{
					"phone": phone,
					"contact_name": "Automatic WhatsApp Deal",
					"text": "first",
					"wa_message_id": "wamid.auto-deal-1",
				}
			)
			first_deal = frappe.db.get_value(
				"WA Conversation",
				conversation,
				"linked_deal",
			)

			self.assertTrue(first_deal)
			self.assertEqual(
				frappe.db.get_value("CRM Deal", first_deal, "mobile_no"),
				phone,
			)
			self.assertEqual(
				frappe.db.get_value("CRM Deal", first_deal, "first_name"),
				"Automatic WhatsApp Deal",
			)

			webhook._store_incoming_event(
				{
					"phone": phone,
					"contact_name": "Automatic WhatsApp Deal",
					"text": "second",
					"wa_message_id": "wamid.auto-deal-2",
				}
			)
			self.assertEqual(
				frappe.db.get_value(
					"WA Conversation",
					conversation,
					"linked_deal",
				),
				first_deal,
			)
		finally:
			frappe.db.rollback()
			frappe.set_user(original_user)

	def test_create_lead_deal_and_relink_to_lead(self):
		frappe.set_user("Administrator")
		conversation = frappe.get_doc(
			{
				"doctype": "WA Conversation",
				"contact_phone": "+15550002888",
				"status": "Open",
				"unread_count": 0,
			}
		).insert(ignore_permissions=True)

		lead_result = webhook.create_crm_record_from_conversation(
			conversation.name,
			"CRM Lead",
			"WhatsApp Acceptance Lead",
		)
		self.assertTrue(lead_result["created"])

		deal_result = webhook.create_crm_record_from_conversation(
			conversation.name,
			"CRM Deal",
			"WhatsApp Acceptance Deal",
		)
		self.assertTrue(deal_result["created"])

		links = frappe.db.get_value(
			"WA Conversation",
			conversation.name,
			["linked_lead", "linked_deal"],
			as_dict=True,
		)
		self.assertEqual(links.linked_lead, lead_result["docname"])
		self.assertEqual(links.linked_deal, deal_result["docname"])

		webhook.link_conversation(
			conversation.name,
			"CRM Lead",
			lead_result["docname"],
		)
		self.assertIsNone(
			frappe.db.get_value(
				"WA Conversation",
				conversation.name,
				"linked_deal",
			)
		)
		frappe.db.rollback()
