frappe.pages["timetable-list"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Time Table"), single_column: true });
	page.main.html(frappe.render_template("timetable_list", {}));
	const root = page.main.find(".asc-timetable-list");
	const $ = (selector) => root.find(selector);
	let rows = [];
	let filtered = [];
	let sports = [];
	let currentPage = 1;
	const pageSize = 10;
	const escapeHtml = (value) => frappe.utils.escape_html(String(value || ""));

	async function loadSports() {
		sports = await frappe.db.get_list("Sport", { fields: ["name", "sport_name"], order_by: "sport_name asc", limit_page_length: 0 }) || [];
		$("#lstSports").append(sports.map((sport) => `<option value="${escapeHtml(sport.name)}">${escapeHtml(sport.sport_name || sport.name)}</option>`).join(""));
	}

	async function loadRows() {
		const response = await frappe.call({ method: "asc_brochure.brochure.api.get_all_timetable", args: { suburb: $("#suburbName").val(), sport: $("#lstSports").val() } });
		rows = response.message || [];
		filtered = rows;
		currentPage = 1;
		render();
	}

	function sportLabel(name) { const sport = sports.find((item) => item.name === name); return sport ? (sport.sport_name || sport.name) : name; }
	function render() {
		const start = (currentPage - 1) * pageSize;
		const pageRows = filtered.slice(start, start + pageSize);
		$("#timetableBody").html(pageRows.length ? pageRows.map((row, index) => `<tr class="even pointer"><td>${start + index + 1}</td><td>${escapeHtml(row.suburb)}</td><td>${escapeHtml(sportLabel(row.sport))}</td><td>${escapeHtml(row.state)}</td><td>${escapeHtml(row.sample_day)}</td><td>${escapeHtml(row.time_data)}</td><td>${escapeHtml(row.camp_abilities)}</td><td>${escapeHtml(row.camp_overview)}</td><td class="last"><a data-edit="${escapeHtml(row.name)}">Update</a> | <a data-delete="${escapeHtml(row.name)}">Delete</a></td></tr>`).join("") : '<tr><td colspan="9" class="text-muted">No timetable content found.</td></tr>');
		const total = Math.ceil(filtered.length / pageSize);
		if (total <= 1) return $("#timetablePagination").empty();
		let pagination = '<ul class="pagination"><li><button data-page="prev" ' + (currentPage === 1 ? "disabled" : "") + '>Previous</button></li>';
		for (let number = 1; number <= total; number += 1) pagination += `<li><button data-page="${number}" class="${number === currentPage ? "active" : ""}">${number}</button></li>`;
		pagination += `<li><button data-page="next" ${currentPage === total ? "disabled" : ""}>Next</button></li></ul>`;
		$("#timetablePagination").html(pagination);
	}

	function openDialog(name) {
		const editing = Boolean(name);
		const dialog = new frappe.ui.Dialog({
			title: editing ? __("Update Time Table") : __("Add New Time Table"),
			fields: [
				{ fieldname: "state", label: __("State"), fieldtype: "Select", options: "ACT\nNSW\nQLD\nSA\nVIC\nWA\nTAS", reqd: 1 },
				{ fieldname: "sport", label: __("Sports"), fieldtype: "Select", options: [""].concat(sports.map((sport) => sport.name)).join("\n"), reqd: 1 },
				{ fieldname: "suburb", label: __("Suburb"), fieldtype: "Data", reqd: 1 },
				{ fieldname: "sample_day", label: __("Sample Day"), fieldtype: "Text" },
				{ fieldname: "time_data", label: __("Time Description"), fieldtype: "Text" },
				{ fieldname: "camp_abilities", label: __("Camps for all Abilities"), fieldtype: "Text" },
				{ fieldname: "camp_overview", label: __("ASC Camps Overview"), fieldtype: "Text" },
			],
			primary_action_label: editing ? __("Update") : __("Save"),
			primary_action: async (values) => {
				const doc = Object.assign({ doctype: "Timetable Content" }, values, editing ? { name } : {});
				await frappe.call({ method: "frappe.client.save", args: { doc } });
				dialog.hide(); frappe.show_alert({ message: __("Time Table saved"), indicator: "green" }); await loadRows();
			},
		});
		if (editing) frappe.db.get_doc("Timetable Content", name).then((doc) => { dialog.set_values(doc); dialog.show(); }); else dialog.show();
	}

	root.on("click", "[data-action=search]", loadRows);
	root.on("click", "[data-action=clear]", () => { $("#suburbName").val(""); $("#lstSports").val(""); loadRows(); });
	root.on("click", "[data-action=add]", () => openDialog());
	root.on("click", "[data-edit]", function () { openDialog($(this).attr("data-edit")); });
	root.on("click", "[data-delete]", function () { const name = $(this).attr("data-delete"); frappe.confirm(__("Are you sure you want to delete this timetable content?"), async () => { await frappe.call({ method: "frappe.client.delete", args: { doctype: "Timetable Content", name } }); frappe.show_alert({ message: __("Time Table deleted"), indicator: "green" }); await loadRows(); }); });
	root.on("click", "[data-page]", function () { const value = $(this).attr("data-page"); const total = Math.ceil(filtered.length / pageSize); currentPage = value === "prev" ? currentPage - 1 : value === "next" ? currentPage + 1 : Number(value); currentPage = Math.max(1, Math.min(total, currentPage)); render(); });
	root.on("keydown", "#suburbName", (event) => { if (event.key === "Enter") loadRows(); });
	loadSports().then(loadRows).catch((error) => frappe.msgprint(error.message || __("Unable to load timetable content.")));
};
