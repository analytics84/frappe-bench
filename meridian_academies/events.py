import frappe
from frappe.utils import today

def on_lead_created(doc, method):
    """Auto-link lead to branch based on logged-in user"""
    user_branch = frappe.db.get_value(
        'Franchise Branch',
        {'manager': frappe.session.user},
        'name'
    )
    if user_branch and not doc.get('academy_branch'):
        doc.academy_branch = user_branch

def on_deal_won(doc, method):
    """
    Triggered when CRM Deal status changes to Won
    Auto-creates an Enrollment record
    """
    if doc.status != 'Won':
        return

    # Check if enrollment already exists for this deal
    existing = frappe.db.exists('Enrollment', {'student_name': doc.lead_name})
    if existing:
        return

    fee_plan = doc.get('fee_plan')
    branch = doc.get('academy_branch')

    if not fee_plan or not branch:
        frappe.logger().warning(
            f"Deal {doc.name} won but missing fee_plan or academy_branch"
        )
        return

    enrollment = frappe.get_doc({
        'doctype': 'Enrollment',
        'student_name': doc.lead_name,
        'fee_plan': fee_plan,
        'branch': branch,
        'enrollment_date': today(),
        'status': 'Active'
    })
    enrollment.insert(ignore_permissions=True)
    frappe.db.commit()

    frappe.msgprint(
        f"Enrollment created for {doc.lead_name} ✅",
        alert=True
    )

def apply_branch_permissions(user):
    """Auto-apply User Permissions for branch managers"""
    branch = frappe.db.get_value(
        'Franchise Branch',
        {'manager': user},
        'name'
    )
    if not branch:
        return

    for doctype in ['CRM Lead', 'CRM Deal', 'Enrollment', 'Trial Class', 'Batch']:
        if not frappe.db.exists('User Permission', {
            'user': user,
            'allow': 'Franchise Branch',
            'for_value': branch
        }):
            frappe.get_doc({
                'doctype': 'User Permission',
                'user': user,
                'allow': 'Franchise Branch',
                'for_value': branch,
                'apply_to_all_doctypes': 1
            }).insert(ignore_permissions=True)

    frappe.db.commit()
    print(f"Permissions set: {user} → {branch}")
