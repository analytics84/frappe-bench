frappe.pages["brochure-generator"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Brochure"), single_column: true });
	page.main.html(frappe.render_template("brochure_generator", {}));

	const root = page.main.find(".asc-brochure-generator");
	const $ = (selector) => root.find(selector);
	let brochureName = null;
	let updateTimer = null;
	let requestNumber = 0;
	let campRequiresPartner = false;

	for (let year = 2016; year < 2050; year += 1) {
		$("#lstYear").append(`<option value="${year}">${year}</option>`);
	}

	function escapeHtml(value) {
		return frappe.utils.escape_html(String(value || ""));
	}

	function formatCampDates(start, end) {
		if (!start) return "";
		const asDate = (value) => new Date(`${value}T00:00:00`);
		const startDate = asDate(start);
		const endDate = end ? asDate(end) : startDate;
		const dateOptions = { day: "numeric", month: "long", year: "numeric" };
		if (!end || start === end) return startDate.toLocaleDateString("en-AU", dateOptions);
		return `${startDate.toLocaleDateString("en-AU", dateOptions)} - ${endDate.toLocaleDateString("en-AU", dateOptions)}`;
	}

	function setTalents(talents) {
		const options = talents.map((talent) => `<option value="${escapeHtml(talent.name)}">${escapeHtml(talent.talent_name)}</option>`).join("");
		$("#lstTalent1").html(`<option value="">--Select Talent 1--</option>${options}`);
		$("#lstTalent2").html(`<option value="">--Select Talent 2--</option>${options}`);
	}

	async function loadTalents(sport) {
		const response = await frappe.call({ method: "asc_brochure.brochure.api.get_all_talents", args: { sport } });
		setTalents(response.message || []);
	}

	async function loadCamps() {
		const response = await frappe.call({ method: "asc_brochure.brochure.api.get_all_camps" });
		const options = (response.message || []).map((camp) => {
			const details = [camp.camp_name, camp.suburb, camp.sport, camp.year].filter(Boolean).join(" — ");
			return `<option value="${escapeHtml(camp.name)}">${escapeHtml(details || camp.name)}</option>`;
		}).join("");
		$("#lstCamp").append(options);
	}

	function clearErrors() { root.find(".error").text(""); }
	function partnerMessage() {
		if (!$("#lstCamp").val() || campRequiresPartner === $("#chkIsPartner").prop("checked")) return "";
		return campRequiresPartner
			? __("This is a partner camp. Tick Is Partner to generate its brochure preview.")
			: __("This is not a partner camp. Untick Is Partner to generate its brochure preview.");
	}
	function showPreviewMessage(message) {
		const iframe = $("#iframePreview");
		iframe.attr("src", "about:blank").prop("hidden", true);
		$("#loader").text(message).show();
	}
	function updatePartnerHint() {
		$("#partnerHint").text(partnerMessage());
	}
	function validate() {
		clearErrors();
		const required = [["#lstCamp", "Please select camp."], ["#lstState", "Please enter state."], ["#lstSports", "Please enter sports."], ["#txtSuburb", "Please enter suburb."], ["#txtDates", "Please enter dates."], ["#lstSeason", "Please enter season."], ["#lstYear", "Please enter year."], ["#txtVenueName", "Please enter venue name."], ["#taVenueAddress", "Please enter venue address."]];
		let valid = true;
		required.forEach(([selector, message]) => {
			if (!String($(selector).val() || "").trim()) { $(selector).closest(".form-group").find(".error").text(message); valid = false; }
		});
		return valid;
	}

	async function persistAndPreview(action = "preview") {
		if (!validate()) return;
		const mismatchMessage = partnerMessage();
		if (mismatchMessage) {
			showPreviewMessage(mismatchMessage);
			updatePartnerHint();
			return;
		}
		const currentRequest = ++requestNumber;
		$("#loader").text("Generating brochure preview…").show();
		const response = await frappe.call({
			method: "asc_brochure.brochure.api.save_brochure_and_get_preview",
			args: {
				camp: $("#lstCamp").val(), is_partner: $("#chkIsPartner").prop("checked") ? 1 : 0,
				talent_1: $("#lstTalent1").val(), talent_2: $("#lstTalent2").val(),
				show_timetable: 1, show_talents: 1, show_venue_map: 1, brochure_name: brochureName,
			},
		});
		if (currentRequest !== requestNumber || !response.message) return;
		if (response.message.valid === false) {
			showPreviewMessage(response.message.message);
			updatePartnerHint();
			return;
		}
		brochureName = response.message.brochure_name;
		const url = response.message.preview_url;
		if (action === "download") { window.open(url.replace("output=preview", "output=download")); return; }
		// Chrome's PDF plugin keeps its zoom and scroll state when an existing
		// iframe is reused. Replace the frame completely so every brochure starts
		// at the top, with one whole A4 page fitting the preview panel. This avoids
		// the misleading blank bands that appear when the plugin restores its old
		// position between two pages.
		// `$` is the page-local finder above, not the global jQuery constructor.
		// Create a DOM iframe directly so a completed API response cannot leave the
		// preview loader visible because the old frame was removed without a replacement.
		const iframe = document.createElement("iframe");
		iframe.id = "iframePreview";
		iframe.className = "preview-frame";
		iframe.title = "Brochure PDF preview";
		$("#iframePreview").replaceWith(iframe);
		iframe.addEventListener("load", () => $("#loader").hide(), { once: true });
		iframe.src = `${url}&_t=${Date.now()}#page=1&zoom=72`;
		iframe.hidden = false;
	}

	function schedulePreview() {
		if (!$("#lstCamp").val()) return;
		clearTimeout(updateTimer);
		updateTimer = setTimeout(() => persistAndPreview(), 550);
	}

	$("#lstCamp").on("change", async function () {
		const campId = $(this).val();
		brochureName = null;
		if (!campId) return;
		const response = await frappe.call({ method: "asc_brochure.brochure.api.get_camp_details", args: { camp_id: campId } });
		const camp = response.message && response.message.camp;
		if (!camp) return;
		$("#lstState").val(camp.state || ""); $("#lstSports").val(camp.sport || "");
		campRequiresPartner = Boolean(Number(camp.is_partner));
		$("#chkIsPartner").prop("checked", false); $("#txtSuburb").val(camp.suburb || "");
		$("#txtDates").val(formatCampDates(camp.camp_date_start, camp.camp_date_end)); $("#lstSeason").val(camp.season || "");
		$("#lstYear").val(camp.year || ""); $("#txtVenueName").val(camp.venue_name || ""); $("#taVenueAddress").val(camp.venue_address || "");
		await loadTalents(camp.sport);
		updatePartnerHint();
		schedulePreview();
	});

	root.on("change", "#chkIsPartner", function () { updatePartnerHint(); schedulePreview(); });
	root.on("change", "#lstTalent1, #lstTalent2", schedulePreview);
	root.find("[data-action=preview]").on("click", () => persistAndPreview());
	root.find("[data-action=download]").on("click", () => persistAndPreview("download"));
	Promise.all([loadCamps(), loadTalents()]).catch((error) => frappe.msgprint(error.message || __("Unable to load brochure data.")));
};
