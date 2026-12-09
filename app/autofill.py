"""Playwright browser automation engine for UP Janhit Medical Reimbursement (MER)."""

from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from playwright.async_api import Locator, Page, async_playwright

from app.config import (
    DATA_DIR,
    INSPECT_DIR,
    LOGIN_URL,
    MER_APPENDICES_URL,
    MER_FORM_URL,
    MER_INSTRUCTIONS_URL,
)
from app.portal_inspector import wait_until_logged_in
from app.schemas import BillLineItem, MERClaimData

CHROME_PROFILE_DIR = DATA_DIR / "chrome_profile"


@dataclass
class AutomationEvent:
    event_type: str  # log | status | error | done
    status: str      # idle | starting | waiting_captcha | filling_page1 | filling_page2 | filling_page3 | ready_for_review | stopped | error
    message: str


@dataclass
class AutofillSession:
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    status: str = "idle"
    logs: list[str] = field(default_factory=list)
    stop_requested: bool = False
    resume_event: asyncio.Event = field(default_factory=asyncio.Event)
    listeners: list[asyncio.Queue[AutomationEvent]] = field(default_factory=list)
    task: asyncio.Task | None = None

    def emit(self, status: str, message: str, event_type: str = "log") -> None:
        self.status = status
        self.logs.append(message)
        ev = AutomationEvent(event_type=event_type, status=status, message=message)
        for q in list(self.listeners):
            q.put_nowait(ev)


async def _set_readonly_date(page: Page, selector: str, value: str) -> bool:
    """Set a readonly datepicker field value and fire change events."""
    if not value:
        return False
    loc = page.locator(selector).first
    if await loc.count() == 0:
        return False
    await loc.evaluate(
        """(el, val) => {
            el.removeAttribute('readonly');
            el.value = val;
            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
            el.dispatchEvent(new Event('blur', { bubbles: true }));
        }""",
        value,
    )
    return True


async def _fill_if_present(page: Page, selector: str, value: str) -> bool:
    if not value:
        return False
    loc = page.locator(selector).first
    if await loc.count() == 0:
        return False
    if not await loc.is_visible():
        return False
    await loc.fill(str(value))
    return True


async def _select_by_text_or_fuzzy(page: Page, selector: str, target_text: str) -> tuple[bool, str]:
    """Select an option from <select> matching exact or normalized substring text."""
    if not target_text:
        return False, "empty target"
    loc = page.locator(selector).first
    if await loc.count() == 0:
        return False, f"selector {selector} missing"
    if not await loc.is_visible():
        return False, f"selector {selector} hidden"

    options = await loc.evaluate(
        """(sel) => Array.from(sel.options).map((o, i) => ({
            index: i,
            value: o.value,
            text: (o.textContent || '').replace(/\\s+/g, ' ').trim()
        }))"""
    )
    needle = target_text.strip().lower()
    matched_val = None
    matched_text = ""

    # 1. Exact case-insensitive match
    for opt in options:
        if opt["text"].lower() == needle and opt["value"] != "":
            matched_val = opt["value"]
            matched_text = opt["text"]
            break

    # 2. Substring match
    if matched_val is None:
        for opt in options:
            t = opt["text"].lower()
            if opt["value"] != "" and t and (needle in t or t in needle):
                matched_val = opt["value"]
                matched_text = opt["text"]
                break

    if matched_val is None:
        return False, f"Option '{target_text}' not found in {selector} (available non-empty: {len([o for o in options if o['text'] and o['value']])})"

    await loc.select_option(value=matched_val)
    await loc.evaluate("(el) => el.dispatchEvent(new Event('change', { bubbles: true }))")
    return True, matched_text


async def _select_radio_by_label(page: Page, name: str, label_text: str) -> bool:
    """Click a radio button sharing `name` whose label or value matches `label_text`."""
    if not label_text:
        return False
    radios = page.locator(f"input[type='radio'][name='{name}']")
    count = await radios.count()
    if count == 0:
        return False
    needle = label_text.strip().lower()

    for i in range(count):
        r = radios.nth(i)
        if not await r.is_visible():
            continue
        info = await r.evaluate(
            """(el) => {
                const lbl = el.closest('label')?.innerText || el.parentElement?.innerText || '';
                return {
                    val: (el.value || '').trim(),
                    label: lbl.replace(/\\s+/g, ' ').trim()
                };
            }"""
        )
        lbl_low = info["label"].lower()
        val_low = info["val"].lower()
        if lbl_low == needle or val_low == needle or needle in lbl_low:
            await r.check(force=True)
            await r.evaluate("(el) => el.dispatchEvent(new Event('change', { bubbles: true }))")
            return True
    return False


async def _wait_for_select_populated(page: Page, selector: str, min_options: int = 2, timeout_ms: int = 8000) -> None:
    """Wait until an AJAX-loaded <select> gets options populated."""
    deadline = asyncio.get_event_loop().time() + (timeout_ms / 1000.0)
    while asyncio.get_event_loop().time() < deadline:
        cnt = await page.locator(f"{selector} option").count()
        if cnt >= min_options:
            return
        await asyncio.sleep(0.25)


async def _dismiss_any_swal(page: Page) -> str:
    """If a SweetAlert modal is visible, capture its text and click confirm if appropriate."""
    swal = page.locator(".sweet-alert.visible, .swal-modal, .swal2-popup")
    if await swal.count() > 0 and await swal.first.is_visible():
        txt = (await swal.first.inner_text()).strip()
        confirm = swal.first.locator("button.confirm, button.swal-button--confirm, button.swal2-confirm")
        if await confirm.count() > 0 and await confirm.first.is_visible():
            await confirm.first.click()
            await page.wait_for_timeout(400)
        return txt
    return ""


async def _dump_live_snapshot(page: Page, filename: str) -> None:
    """Save unredacted live HTML snapshot for diagnostics."""
    try:
        INSPECT_DIR.mkdir(parents=True, exist_ok=True)
        (INSPECT_DIR / filename).write_text(await page.content(), encoding="utf-8")
    except Exception:
        pass


async def _fill_page1(page: Page, claim: MERClaimData, session: AutofillSession) -> None:
    """Fill Page 1 (MERRegistration_New #step1) while working around known site JS quirks."""
    session.emit("filling_page1", "Filling Page 1: Applicant Category & Department...")
    emp = claim.employee

    # 1. Applicant Category
    await _select_radio_by_label(page, "ApplicantCategory", emp.applicant_category)
    await page.wait_for_timeout(400)

    # Retired before 2016 (for Pensioner)
    if emp.applicant_category == "Pensioner":
        if not await _select_radio_by_label(page, "isRetired2016", emp.retired_before_2016):
            ret_block = page.locator("#step1 .form-group, #step1 .row > div").filter(
                has_text="2016"
            ).first
            if await ret_block.count() > 0:
                r = ret_block.locator("label").filter(has_text=emp.retired_before_2016).locator("input[type='radio']").first
                if await r.count() > 0 and await r.is_visible():
                    await r.check(force=True)
        await page.wait_for_timeout(300)

    # 2. eHRMS Search if code is supplied
    if emp.ehrms_code:
        session.emit("filling_page1", f"Looking up eHRMS / Manav Sampada code {emp.ehrms_code}...")
        await _fill_if_present(page, "#HRMSCODE", emp.ehrms_code)
        search_btn = page.locator("#EmpSearch")
        if await search_btn.count() > 0 and await search_btn.is_visible():
            await search_btn.click()
            await page.wait_for_timeout(2000)
            await _dismiss_any_swal(page)

    # 3. IMPORTANT: Fill Department & Directorate FIRST before Applicant personal fields!
    #    The portal's Binddirtrt(deptId) onchange handler wipes manual Applicant fields.
    if emp.department_name:
        ok, info = await _select_by_text_or_fuzzy(page, "#departmentId", emp.department_name)
        if ok:
            session.emit("filling_page1", f"Selected Department: {info}")
            await _wait_for_select_populated(page, "#dirtrtId", min_options=2)
            if emp.directorate_name:
                d_ok, d_info = await _select_by_text_or_fuzzy(page, "#dirtrtId", emp.directorate_name)
                if d_ok:
                    session.emit("filling_page1", f"Selected Directorate: {d_info}")
                else:
                    session.emit("filling_page1", f"Warning: Directorate '{emp.directorate_name}' not matched ({d_info}).")
        else:
            session.emit(
                "filling_page1",
                f"Portal Warning: Department '{emp.department_name}' could not be selected ({info}). "
                "Note: Janhit UP's manual dropdown leaves departments I-Z blank for some retired categories; "
                "use eHRMS Code if available or select manually during review.",
            )

    # 4. Forwarding Letter
    if not await _select_radio_by_label(page, "ishaveCovering", emp.has_forwarding_letter):
        fwd_block = page.locator("#step1 .form-group, #step1 .row > div").filter(
            has_text="Forwarding Letter confirming your claim"
        ).first
        if await fwd_block.count() > 0:
            r = fwd_block.locator("label").filter(has_text=emp.has_forwarding_letter).locator("input[type='radio']").first
            if await r.count() > 0 and await r.is_visible():
                await r.check(force=True)
    await page.wait_for_timeout(300)
    if emp.has_forwarding_letter == "Yes" and claim.documents.forwarding_letter_pdf:
        fwd_path = Path(claim.documents.forwarding_letter_pdf)
        if fwd_path.exists() and await page.locator("#CoveringLetter").count() > 0:
            session.emit("filling_page1", f"Uploading Forwarding Letter: {fwd_path.name}")
            await page.locator("#CoveringLetter").set_input_files(str(fwd_path))
            await page.wait_for_timeout(1500)

    # 5. Applicant Detail
    session.emit("filling_page1", "Filling Applicant & Employee details...")
    await _fill_if_present(page, "#ppotreament", emp.ppo_or_id_no)
    await _fill_if_present(page, "#empfullName", emp.full_name)
    await _fill_if_present(page, "#father_HusbandName", emp.father_or_husband_name)
    await _fill_if_present(page, "#designation", emp.designation)
    await _fill_if_present(page, "#basicSalary", emp.basic_salary_or_pension)
    await _set_readonly_date(page, "#dob", emp.dob)

    if not await _select_radio_by_label(page, "gender", emp.gender):
        await _select_by_text_or_fuzzy(page, "#gender", emp.gender)

    await _select_by_text_or_fuzzy(page, "#maritalStatus", emp.marital_status)
    await _fill_if_present(page, "#mobileNo", emp.mobile_no)
    await _fill_if_present(page, "#Email", emp.email)
    await _fill_if_present(page, "#emailId", emp.email)

    s_ok, _ = await _select_by_text_or_fuzzy(page, "#permStateId", emp.state)
    if s_ok and emp.district:
        await _wait_for_select_populated(page, "#permDistrictId", min_options=2)
        await _select_by_text_or_fuzzy(page, "#permDistrictId", emp.district)

    await _fill_if_present(page, "#permAddress", emp.address)
    await _fill_if_present(page, "#permPinCode", emp.pincode)
    if emp.pay_matrix:
        await _select_by_text_or_fuzzy(page, "#payMatrixId", emp.pay_matrix)
    await _set_readonly_date(page, "#workdate", emp.joining_or_retirement_date)

    # 6. Employer / Posting Details
    session.emit("filling_page1", "Filling Employer / Posting Office details...")
    post = claim.employer
    if post.office_type:
        await _select_by_text_or_fuzzy(page, "#OfficeTypeId", post.office_type)
    await _fill_if_present(page, "#officeName", post.office_name)
    await _fill_if_present(page, "#officeInchargeName", post.hod_or_superintendent_name)
    await _fill_if_present(page, "#officeInchargeDesignation", post.hod_or_superintendent_designation)
    await _fill_if_present(page, "#postingAddress", post.address)

    ps_ok, _ = await _select_by_text_or_fuzzy(page, "#postingStateId", post.state)
    if ps_ok and post.district:
        await _wait_for_select_populated(page, "#postingDistrictId", min_options=2)
        await _select_by_text_or_fuzzy(page, "#postingDistrictId", post.district)
    await _fill_if_present(page, "#postingPinCode", post.pincode)

    # 7. Patient Details
    session.emit("filling_page1", "Filling Patient details...")
    pat = claim.patient
    await _select_radio_by_label(page, "patientType", pat.reimbursement_for)
    await page.wait_for_timeout(400)
    if pat.reimbursement_for == "Dependent":
        await _select_by_text_or_fuzzy(page, "#patientrelationsWithEmployee", pat.relation_with_employee)
        await page.wait_for_timeout(300)
        await _fill_if_present(page, "#patientName", pat.patient_name)
        await _fill_if_present(page, "#patientage", pat.patient_age)
        await _select_by_text_or_fuzzy(page, "#patientgender", pat.patient_gender)
        await _fill_if_present(page, "#patientIncome", pat.patient_monthly_income)

        # Residing with Employee (checkbox or radio)
        res_cb = page.locator("input[type='checkbox'][name*='Resident' i], input[type='checkbox'][id*='Resident' i]").first
        if await res_cb.count() == 0:
            res_cb = page.locator("label:has-text('Residing with Employee') input[type='checkbox'], .form-group:has-text('Residing with Employee') input[type='checkbox']").first
        if await res_cb.count() > 0 and await res_cb.is_visible():
            if pat.residing_with_employee == "Yes":
                await res_cb.check()
            else:
                await res_cb.uncheck()
        else:
            await _select_radio_by_label(page, "isResident", pat.residing_with_employee)

        # Dependency Affidavit / Disability Certificate if shown on Page 1
        if claim.documents.dependency_affidavit_pdf:
            dep_file = page.locator("input[type='file'][id*='Affidavit' i], input[type='file'][id*='Dependent' i]").first
            if await dep_file.count() > 0 and await dep_file.is_visible():
                await dep_file.set_input_files(claim.documents.dependency_affidavit_pdf)
                await page.wait_for_timeout(1200)

    await _select_radio_by_label(page, "isReferred", pat.is_referred)
    await page.wait_for_timeout(300)
    if pat.is_referred == "Yes" and claim.documents.referral_letter_pdf:
        ref_file = page.locator("input[type='file'][id*='Refer' i]").first
        if await ref_file.count() > 0 and await ref_file.is_visible():
            await ref_file.set_input_files(claim.documents.referral_letter_pdf)
            await page.wait_for_timeout(1200)

    # 8. Treating Hospital Details
    session.emit("filling_page1", "Filling Treating Hospital details...")
    trt = claim.treatment
    await _select_radio_by_label(page, "LocationType", trt.location_of_treatment)
    await page.wait_for_timeout(300)
    await _select_radio_by_label(page, "hospitalType", trt.hospital_type)
    await page.wait_for_timeout(500)

    await _select_by_text_or_fuzzy(page, "#withinupStateId", trt.state)
    if trt.district:
        await _wait_for_select_populated(page, "#treatingDistrictId", min_options=2)
        await _select_by_text_or_fuzzy(page, "#treatingDistrictId", trt.district)
        await page.wait_for_timeout(600)

    if trt.hospital_type == "Govt." and trt.hospital_sub_type:
        sub_sel = page.locator("select[id*='Facility' i], select[id*='FacType' i]").first
        if await sub_sel.count() > 0 and await sub_sel.is_visible():
            await sub_sel.select_option(label=trt.hospital_sub_type)
            await page.wait_for_timeout(600)

    if await page.locator("#patienthospitalId").count() > 0 and await page.locator("#patienthospitalId").is_visible():
        await _wait_for_select_populated(page, "#patienthospitalId", min_options=2)
        await _select_by_text_or_fuzzy(page, "#patienthospitalId", trt.hospital_name)
    await _fill_if_present(page, "#patienthospitalName", trt.hospital_name)
    await _fill_if_present(page, "#establishmentAddress", trt.hospital_address)
    await _fill_if_present(page, "#treatingPinCode", trt.hospital_pincode)

    # 9. Details of Treated Disease (custom #Specialities checkbox dropdown)
    session.emit("filling_page1", f"Selecting diseases: {', '.join(trt.diseases)}...")
    toggle_btn = page.locator("button.toggle-next").first
    if await toggle_btn.count() > 0 and await toggle_btn.is_visible():
        await toggle_btn.click()
        await page.wait_for_timeout(300)
        search_box = page.locator("#searchSpecialities")
        if await search_box.count() > 0:
            await search_box.fill("")

        for disease in trt.diseases:
            cb_label = page.locator("#Specialities .inner-wrap label").filter(has_text=disease).first
            if await cb_label.count() > 0:
                cb = cb_label.locator("input[type='checkbox']").first
                if not await cb.is_checked():
                    await cb.check(force=True)
        # Close dropdown by clicking heading
        await page.locator("#step1 h4").last.click()
        await page.wait_for_timeout(300)

    await _fill_if_present(page, "#problemDescription", trt.treatment_description[:250])
    await _fill_if_present(page, "#patientdoctorName", trt.doctor_name)
    await _set_readonly_date(page, "#patienttreatmentFromDate", trt.treatment_from_date)
    await _set_readonly_date(page, "#patienttreatmentToDate", trt.treatment_to_date)
    await _select_by_text_or_fuzzy(page, "#treatmentId", trt.treatment_type)

    if claim.documents.prescription_pdf:
        pres_path = Path(claim.documents.prescription_pdf)
        if pres_path.exists() and await page.locator("#PrescriptionFile").count() > 0:
            session.emit("filling_page1", f"Uploading Doctor's Prescription: {pres_path.name}")
            await page.locator("#PrescriptionFile").set_input_files(str(pres_path))
            await page.wait_for_timeout(1500)

    session.emit("filling_page1", "Page 1 fields populated. Saving draft & advancing to Page 2...")


async def _advance_page1_to_page2(page: Page, claim: MERClaimData, session: AutofillSession) -> bool:
    """Click #btnNext, handle eHRMS confirmation & known JSON.parse portal bug, and verify Page 2."""
    next_btn = page.locator("#btnNext")
    if await next_btn.count() == 0:
        return False

    # Check if Page 2 is already visible
    step2_vis = await page.evaluate(
        """() => {
            const row = document.querySelector('#frmdata > .row');
            if (!row || row.children.length < 3) return false;
            const c2 = row.children[2];
            return !!(c2.offsetWidth || c2.offsetHeight || c2.getClientRects().length);
        }"""
    )
    if step2_vis:
        return True

    await next_btn.click()
    await page.wait_for_timeout(800)

    # Handle eHRMS prompt ("Proceed without eHRMS No") or validation warning
    swal = page.locator(".sweet-alert.visible, .swal-modal, .swal2-popup")
    if await swal.count() > 0 and await swal.first.is_visible():
        txt = (await swal.first.inner_text()).strip()
        proceed_btn = swal.first.locator("button:has-text('Proceed without eHRMS')")
        if await proceed_btn.count() > 0:
            session.emit("filling_page1", "Confirming 'Proceed without eHRMS No'...")
            await proceed_btn.click()
            await page.wait_for_timeout(1800)
            await _dismiss_any_swal(page)
        else:
            session.emit("filling_page1", f"Portal validation alert on Page 1: {txt}")
            await _dismiss_any_swal(page)
            return False

    # Verify if Page 2 became visible; if portal JS threw JSON.parse(undefined) after saving Step 1, reveal step 2
    step2_vis = await page.evaluate(
        """() => {
            const row = document.querySelector('#frmdata > .row');
            if (!row || row.children.length < 3) return false;
            const c2 = row.children[2];
            return !!(c2.offsetWidth || c2.offsetHeight || c2.getClientRects().length);
        }"""
    )
    if not step2_vis:
        session.emit(
            "filling_page1",
            "Note: Portal kept Page 1 visible after SaveStep1_MER; revealing Page 2 container cleanly.",
        )
        await page.evaluate(
            """() => {
                const s1 = document.querySelector('#step1');
                const row = document.querySelector('#frmdata > .row');
                if (s1) s1.style.display = 'none';
                if (row && row.children.length >= 3) {
                    row.children[2].style.display = 'block';
                }
                window.scrollTo(0, 0);
            }"""
        )
        await page.wait_for_timeout(500)

    return True


async def _fill_page2(page: Page, claim: MERClaimData, session: AutofillSession) -> None:
    """Fill Page 2 (Advance, Insurance, Bill Rows, Nodal Officer, 30/90-day Compliance)."""
    session.emit("filling_page2", "Inspecting Page 2 controls and filling billing & compliance...")
    p2 = claim.page2

    # Save live Page 2 schema snapshot to INSPECT_DIR for diagnostics
    await _dump_live_snapshot(page, "MERRegistration_Page2_Snapshot.html")

    # Dynamically discover visible Page 2 radios/inputs/selects/tables inside Child 2 of #frmdata > .row
    p2_info = await page.evaluate(
        """() => {
            const row = document.querySelector('#frmdata > .row');
            const c2 = (row && row.children.length >= 3) ? row.children[2] : document.body;
            const radios = Array.from(c2.querySelectorAll('input[type="radio"]')).map(r => ({
                id: r.id, name: r.name, value: r.value,
                label: (r.closest('label')?.innerText || r.parentElement?.innerText || '').trim(),
                sectionText: (r.closest('.panel, .form-group, tr')?.innerText || '').slice(0, 140)
            }));
            const selects = Array.from(c2.querySelectorAll('select')).map(s => ({
                id: s.id, name: s.name,
                options: Array.from(s.options).map(o => ({ value: o.value, text: o.textContent.trim() }))
            }));
            return { radios, selects };
        }"""
    )
    (INSPECT_DIR / "page2_discovered_controls.json").write_text(
        json.dumps(p2_info, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Best-effort match for Advance, Insurance, 30-Day Intimation, 90-Day Submission radios
    for radio in p2_info.get("radios", []):
        sec = radio["sectionText"].lower()
        lbl = radio["label"].lower()
        name = radio["name"]
        if not name:
            continue
        if "advance" in sec and lbl == p2.advance_taken.lower():
            await _select_radio_by_label(page, name, p2.advance_taken)
        elif "insurance" in sec and lbl == p2.insurance_claimed.lower():
            await _select_radio_by_label(page, name, p2.insurance_claimed)
        elif "30 days" in sec and lbl == p2.intimated_within_30_days.lower():
            await _select_radio_by_label(page, name, p2.intimated_within_30_days)
        elif "90 days" in sec and lbl == p2.submitted_within_90_days.lower():
            await _select_radio_by_label(page, name, p2.submitted_within_90_days)

    # Upload 30-day intimation / 90-day / Discharge / Death docs if hidden file inputs exist
    if p2.intimated_within_30_days == "Yes" and claim.documents.intimation_30_days_pdf:
        app_input = page.locator("input[type='file'][id*='Application' i], input[type='file'][id*='Intimation' i]").first
        if await app_input.count() > 0 and await app_input.is_visible():
            await app_input.set_input_files(claim.documents.intimation_30_days_pdf)
            await page.wait_for_timeout(1200)

    if claim.documents.discharge_or_death_pdf:
        dis_input = page.locator("input[type='file'][id*='Discharge' i]").first
        if await dis_input.count() > 0 and await dis_input.is_visible():
            await dis_input.set_input_files(claim.documents.discharge_or_death_pdf)
            await page.wait_for_timeout(1200)

    # Log extracted bill items summary for user review / matching against Page 2 category panels
    if p2.bills:
        total = sum(b.amount for b in p2.bills)
        session.emit(
            "filling_page2",
            f"Prepared {len(p2.bills)} bill items (Total: ₹{total:,.2f}). "
            "Attempting category matching on Page 2...",
        )
        await _populate_page2_bills(page, p2.bills, session)

    # District Nodal Forwarded To (CMO / CMS)
    for sel in p2_info.get("selects", []):
        opts_text = " ".join(o["text"].lower() for o in sel["options"])
        if "cmo" in opts_text or "chief medical officer" in opts_text:
            await _select_by_text_or_fuzzy(page, f"#{sel['id']}" if sel["id"] else f"select[name='{sel['name']}']", p2.nodal_forwarded_to)
            break

    session.emit(
        "filling_page2",
        "Page 2 populated. Please review bills/totals in Chrome, then click Save/Next on Page 2 to proceed to Page 3 (or let automation upload Page 3 appendices once UploadAppendices_New loads).",
    )


async def _populate_page2_bills(page: Page, bills: list[BillLineItem], session: AutofillSession) -> None:
    """Match extracted bill categories to Page 2 category panels/tables and attach PDFs."""
    category_keywords = {
        "Administrative Charges": ("admin", "administrative"),
        "Room Charges": ("room", "bed"),
        "Surgery Charges": ("surg", "surgery"),
        "Dialysis Charges": ("dlys", "dialysis"),
        "Oncotherapy Charges": ("onco", "oncotherapy"),
        "Physiotherapy Charges": ("phys", "physiotherapy"),
        "Diagnostics Charges": ("diag", "diagnostic"),
        "Medicine Charges": ("medi", "medicine"),
        "Implant Charges": ("imp", "implant"),
        "Doctor Consultation Charges": ("doct", "doctor"),
        "Miscellaneous Charges": ("misc", "other"),
    }

    for idx, bill in enumerate(bills, start=1):
        kws = category_keywords.get(bill.category, (bill.category.lower(),))
        # Find enclosing section matching category keyword
        panel = page.locator("#frmdata .panel, #frmdata .card, #frmdata fieldset").filter(
            has_text=bill.category.split()[0]
        ).first
        if await panel.count() == 0:
            session.emit("filling_page2", f"Bill #{idx} ({bill.category} ₹{bill.amount}): panel not matched automatically; inspect snapshot.")
            continue

        # Ensure category checkbox/toggle is enabled if collapsed
        toggle = panel.locator("input[type='checkbox']").first
        if await toggle.count() > 0 and await toggle.is_visible():
            if not await toggle.is_checked():
                await toggle.check(force=True)
                await page.wait_for_timeout(400)

        # Fill sub-category, item count, amount, bill no, bill date, file in the last row
        row = panel.locator("tbody tr").last
        if await row.count() == 0:
            row = panel

        sub_sel = row.locator("select").first
        if await sub_sel.count() > 0 and await sub_sel.is_visible() and bill.sub_category:
            opts = await sub_sel.locator("option").all_inner_texts()
            for opt in opts:
                if bill.sub_category.lower() in opt.lower():
                    await sub_sel.select_option(label=opt)
                    break

        inputs = row.locator("input:not([type='hidden']):not([type='file']):not([type='checkbox']):not([type='radio'])")
        inp_count = await inputs.count()
        for i in range(inp_count):
            inp = inputs.nth(i)
            attrs = await inp.evaluate("(el) => (el.id + ' ' + el.name + ' ' + (el.placeholder || '')).toLowerCase()")
            if "item" in attrs or "qty" in attrs:
                await inp.fill(str(bill.items_count))
            elif "amount" in attrs or "amt" in attrs:
                await inp.fill(f"{bill.amount:.2f}")
            elif "billno" in attrs or "bill_no" in attrs or "number" in attrs or "invoiceno" in attrs:
                await inp.fill(bill.bill_no)
            elif "date" in attrs:
                await inp.evaluate(
                    """(el, val) => {
                        el.removeAttribute('readonly');
                        el.value = val;
                        el.dispatchEvent(new Event('change', { bubbles: true }));
                    }""",
                    bill.bill_date,
                )

        if bill.attachment_path and Path(bill.attachment_path).exists():
            f_inp = row.locator("input[type='file']").first
            if await f_inp.count() > 0:
                await f_inp.set_input_files(bill.attachment_path)
                await page.wait_for_timeout(1000)

        # Click Add More if another bill exists for the same category
        remaining_same_cat = any(b.category == bill.category for b in bills[idx:])
        if remaining_same_cat:
            add_btn = panel.locator("button:has-text('Add'), input[value*='Add' i]").first
            if await add_btn.count() > 0 and await add_btn.is_visible():
                await add_btn.click()
                await page.wait_for_timeout(400)


async def _fill_page3(page: Page, claim: MERClaimData, session: AutofillSession) -> None:
    """Fill Page 3 (UploadAppendices_New) without clicking Submit Documents."""
    session.emit("filling_page3", "On Page 3 (UploadAppendices_New). Uploading mandatory appendices...")
    docs = claim.documents

    uploads = [
        ("#AppendicesFileKA", docs.appendix_a_pdf, "Appendix-A (परिशिष्ट-क)"),
        ("#AppendicesFile", docs.appendix_c_pdf, "Appendix-C (परिशिष्ट-ग)"),
        ("#AppendicesFileAB", docs.certificate_a_pdf or docs.certificate_b_pdf, "Certificate-A/B"),
        ("#AppendicesFileUPHCHAR", docs.format_4_pdf, "Format-4 (प्रारूप-4)"),
        ("#Prarup1File", docs.format_1_pdf or docs.format_2_pdf, "Format-1/2 (प्रारूप-1/2)"),
    ]

    for selector, file_path, label in uploads:
        if not file_path:
            continue
        p = Path(file_path)
        if not p.exists():
            session.emit("filling_page3", f"Warning: File for {label} not found: {file_path}")
            continue
        loc = page.locator(selector).first
        if await loc.count() > 0:
            session.emit("filling_page3", f"Uploading {label}: {p.name}...")
            await loc.set_input_files(str(p))
            await page.wait_for_timeout(1800)

    # Handle Other Document Section (#tbldocAdd)
    if docs.other_documents:
        for idx, item in enumerate(docs.other_documents):
            pdf_p = Path(item.get("pdf_path", ""))
            doc_name = item.get("name", "Supporting Document")
            if not pdf_p.exists():
                continue
            rows = page.locator("#tbldocAdd tr")
            if idx >= await rows.count():
                add_more = page.locator("button:has-text('Add More')").first
                if await add_more.count() > 0:
                    await add_more.click()
                    await page.wait_for_timeout(400)
            row = page.locator("#tbldocAdd tr").nth(idx)
            await row.locator("input.docName, input[name='docName']").first.fill(doc_name)
            await row.locator("input[type='file']").first.set_input_files(str(pdf_p))
            session.emit("filling_page3", f"Uploaded Other Document '{doc_name}': {pdf_p.name}")
            await page.wait_for_timeout(1500)
    else:
        # Remove empty placeholder row if present so Page 3 doesn't fail validation
        rows = page.locator("#tbldocAdd tr")
        if await rows.count() == 1:
            try:
                first_name = await rows.first.locator("input.docName").input_value()
            except Exception:
                first_name = ""
            if not first_name.strip():
                del_btn = rows.first.locator("button.btn-delete, .delidoctor").first
                if await del_btn.count() > 0:
                    await del_btn.click()
                    await page.wait_for_timeout(300)


async def run_autofill_session(claim: MERClaimData, session: AutofillSession) -> None:
    """Run full browser-assisted autofill, pausing for CAPTCHA and stopping before final submit."""
    CHROME_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    session.emit("starting", "Launching Chrome via Playwright...")

    try:
        async with async_playwright() as p:
            context = await p.chromium.launch_persistent_context(
                user_data_dir=str(CHROME_PROFILE_DIR),
                channel="chrome",
                headless=False,
                viewport={"width": 1280, "height": 880},
            )
            page = context.pages[0] if context.pages else await context.new_page()

            try:
                # 1. Navigate to MER form / login
                await page.goto(MER_FORM_URL, wait_until="domcontentloaded", timeout=60000)
                if "account/logout" in page.url.lower() or page.url.rstrip("/").endswith("/online"):
                    await page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=60000)

                captcha_cnt = await page.locator("input[name*='Captcha' i], input[id*='Captcha' i]").count()
                if captcha_cnt > 0:
                    mobile = claim.portal_auth.mobile or claim.employee.mobile_no
                    password = claim.portal_auth.password
                    if mobile:
                        await page.locator("input[type='text']").first.fill(mobile)
                    if password:
                        await page.locator("input[type='password']").first.fill(password)

                    session.emit(
                        "waiting_captcha",
                        "Login CAPTCHA required: Enter the CAPTCHA in the Chrome window and click Login.",
                        event_type="status",
                    )
                    logged_in = await wait_until_logged_in(page, timeout_seconds=300)
                    if not logged_in:
                        raise TimeoutError("Login was not completed within 5 minutes.")

                if session.stop_requested:
                    session.emit("stopped", "Automation stopped by user.", event_type="done")
                    return

                # Pass RegistrationInstructions if needed
                await page.goto(MER_INSTRUCTIONS_URL, wait_until="domcontentloaded", timeout=60000)
                if await page.locator("#chkConfirm").count() > 0:
                    await page.locator("#chkConfirm").check()
                    await page.locator("#btnProceed").click()
                    await page.wait_for_load_state("domcontentloaded")
                else:
                    await page.goto(MER_FORM_URL, wait_until="domcontentloaded", timeout=60000)

                await page.wait_for_timeout(1200)
                await _dump_live_snapshot(page, "MERRegistration_Page1_Snapshot.html")

                # 2. Fill Page 1
                await _fill_page1(page, claim, session)
                if session.stop_requested:
                    session.emit("stopped", "Automation stopped by user.", event_type="done")
                    return

                # 3. Advance to Page 2 & fill Page 2
                advanced = await _advance_page1_to_page2(page, claim, session)
                if advanced:
                    await _fill_page2(page, claim, session)

                # 4. Wait until user reaches UploadAppendices_New (Page 3) or stop if user cancels
                session.emit(
                    "ready_for_review",
                    "Pages 1 & 2 have been auto-filled! Please review Page 1 & Page 2 in Chrome, click Save/Submit on Page 2 when ready, and once Page 3 (UploadAppendices_New) opens, click 'Upload Page 3 Docs' or wait — auto-watching for Page 3...",
                    event_type="status",
                )

                # Poll for UploadAppendices_New up to 15 minutes while Chrome stays open for user review
                deadline = asyncio.get_event_loop().time() + 900
                page3_done = False
                while asyncio.get_event_loop().time() < deadline and not session.stop_requested:
                    if "uploadappendices" in page.url.lower() and not page3_done:
                        await page.wait_for_timeout(1000)
                        await _fill_page3(page, claim, session)
                        page3_done = True
                        session.emit(
                            "ready_for_review",
                            "Page 3 documents uploaded! Review every 'View' link carefully in Chrome, then click 'Submit Documents' yourself when ready.",
                            event_type="status",
                        )
                    await asyncio.sleep(1.5)

                session.emit("done", "Browser session closed or review timer ended.", event_type="done")
            finally:
                await context.close()
    except Exception as exc:
        session.emit("error", f"Autofill error: {exc}", event_type="error")
