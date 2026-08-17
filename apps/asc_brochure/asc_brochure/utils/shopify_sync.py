"""Shopify Admin API sync, scaffolded but not live-tested.

No Shopify Admin API credentials were available while building this app, so
this has been exercised against the API's shape from its public docs only,
not against the real australiansportscamps.com.au store. Before relying on
it: set `shopify_store` and `shopify_api_key` in site_config.json (see
README.md), then dry-run `sync_camps_from_shopify` and check the mapping
below actually fits how camps are tagged as Shopify products in this store -
the tag-parsing convention here is a best guess, not confirmed.
"""

import frappe
import requests

API_VERSION = "2024-01"


def _get_config():
	store = frappe.conf.get("shopify_store")
	api_key = frappe.conf.get("shopify_api_key")
	if not store or not api_key:
		frappe.throw(
			frappe._(
				"Shopify sync is not configured. Set shopify_store and shopify_api_key "
				"in site_config.json - see README.md."
			)
		)
	return store, api_key


@frappe.whitelist()
def sync_camps_from_shopify():
	"""Pull products from Shopify and upsert Camp records where a matching camp_id doesn't already exist."""
	store, api_key = _get_config()
	url = f"https://{store}/admin/api/{API_VERSION}/products.json?limit=250"
	response = requests.get(url, headers={"X-Shopify-Access-Token": api_key}, timeout=30)
	response.raise_for_status()
	products = response.json().get("products", [])

	created, skipped = 0, 0
	for product in products:
		camp_id = f"SHOPIFY-{product['id']}"
		if frappe.db.exists("Camp", camp_id):
			skipped += 1
			continue

		mapped = _map_product_to_camp(product)
		if not mapped:
			skipped += 1
			continue

		doc = frappe.get_doc({"doctype": "Camp", "camp_id": camp_id, **mapped})
		doc.insert(ignore_permissions=True)
		created += 1

	frappe.db.commit()
	return {"created": created, "skipped": skipped, "total_products": len(products)}


def _map_product_to_camp(product):
	"""Best-effort Shopify product -> Camp field mapping.

	Assumes tags carry sport/state/suburb, e.g. "sport:Tennis, state:NSW,
	suburb:Chatswood" - confirm this against real product tagging before use.
	"""
	title = product.get("title")
	if not title:
		return None

	tags = {}
	for tag in (product.get("tags") or "").split(","):
		if ":" in tag:
			key, value = tag.split(":", 1)
			tags[key.strip().lower()] = value.strip()

	return {
		"camp_name": title,
		"sport": tags.get("sport"),
		"state": tags.get("state"),
		"suburb": tags.get("suburb"),
	}
