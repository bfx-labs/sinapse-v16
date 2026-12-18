import frappe


def set_visit_case_type(doc, method=None):
    # Clear referral details if Patient Type is not Referral
    if doc.custom_case_type != "Referral":
        doc.custom_referral_source = None
        doc.custom_doctor_name = None
        doc.custom_nurse_name = None
        doc.custom_social_media_name = None
        doc.custom_others = None
