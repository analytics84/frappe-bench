const TOGGLE_FIELDS = ["show_timetable", "show_talents", "show_venue_map", "is_partner"];

frappe.ui.form.on("Brochure", {
	refresh: function (frm) {
		apply_toggle_sliders(frm);
		add_download_button(frm);
		render_preview_if_needed(frm);
	},

	camp: function (frm) {
		if (!frm.doc.camp) return;
		frappe.call({
			method: "asc_brochure.brochure.api.get_camp_details",
			args: { camp_id: frm.doc.camp },
			callback: function (r) {
				if (!r.message || !r.message.camp) return;
				const camp = r.message.camp;
				frm.set_value("state", camp.state);
				frm.set_value("suburb", camp.suburb);
				frm.set_value("sport", camp.sport);
				frm.set_value("venue_name", camp.venue_name);
				frm.set_value("venue_address", camp.venue_address);
				frm.set_value("camp_date_start", camp.camp_date_start);
				frm.set_value("camp_date_end", camp.camp_date_end);
				frm.set_value("season", camp.season);
				frm.set_value("year", camp.year);
				frm.set_value("camp_type", camp.camp_type);
				frm.set_value("is_partner", camp.is_partner);
				request_save(frm);
			},
		});
	},

	talent_1: request_save,
	talent_2: request_save,
	show_timetable: request_save,
	show_talents: request_save,
	show_venue_map: request_save,
	is_partner: request_save,
});

function request_save(frm) {
	// Guarded + debounced: several field handlers can fire in the same tick
	// (e.g. camp auto-fill sets 10 fields), and frm.save() itself triggers a
	// 'refresh' event on completion - without a guard here that cascades into
	// a runaway save/refresh loop.
	if (!frm.doc.camp || frm.is_new() || frm.__brochure_saving) return;
	frm.__brochure_saving = true;
	frm.save().finally(() => {
		frm.__brochure_saving = false;
	});
}

function render_preview_if_needed(frm) {
	const $wrapper = frm.fields_dict.brochure_preview.$wrapper.find("#brochure-preview-wrapper");
	if (!$wrapper.length) return;

	if (frm.is_new() || !frm.doc.camp) {
		$wrapper.html('<p class="text-muted brochure-preview-loader">Select a Camp and save to preview the brochure.</p>');
		return;
	}

	// frm.doc.modified only changes on an actual persisted save, so this key
	// only re-renders the iframe when the brochure genuinely changed - any
	// extra 'refresh' events for the same saved state are no-ops.
	const renderKey = frm.doc.modified || frm.doc.name;
	if (frm.__last_rendered_preview === renderKey) return;
	frm.__last_rendered_preview = renderKey;

	$wrapper.html('<div class="brochure-preview-loader">Loading preview…</div>');
	const src =
		"/api/method/asc_brochure.brochure.api.generate_brochure_pdf" +
		`?brochure_name=${encodeURIComponent(frm.doc.name)}&output=preview&_t=${Date.now()}`;
	$wrapper.empty().append($(`<iframe src="${src}"></iframe>`));
}

function add_download_button(frm) {
	if (frm.is_new() || !frm.doc.camp) return;
	frm.add_custom_button(__("Download PDF"), function () {
		window.open(
			"/api/method/asc_brochure.brochure.api.generate_brochure_pdf" +
				`?brochure_name=${encodeURIComponent(frm.doc.name)}&output=download`
		);
	});
}

function apply_toggle_sliders(frm) {
	TOGGLE_FIELDS.forEach((fieldname) => {
		const field = frm.fields_dict[fieldname];
		if (!field) return;
		field.$wrapper.find("input[type=checkbox]").addClass("brochure-toggle-slider");
	});
}
