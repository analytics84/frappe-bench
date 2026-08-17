frappe.pages["talents-list"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Talents"), single_column: true });
	page.main.html(frappe.render_template("talents_list", {}));
	const root = page.main.find(".asc-talents-list");
	const $ = (selector) => root.find(selector);
	let talents = [];
	let filtered = [];
	let sports = [];
	let currentPage = 1;
	const pageSize = 10;

	const escapeHtml = (value) => frappe.utils.escape_html(String(value || ""));
	const dateTime = (value) => value ? frappe.datetime.str_to_user(value) : "";

	async function loadSports() {
		const response = await frappe.db.get_list("Sport", { fields: ["name", "sport_name"], order_by: "sport_name asc", limit_page_length: 0 });
		sports = response || [];
		const options = sports.map((sport) => `<option value="${escapeHtml(sport.name)}">${escapeHtml(sport.sport_name || sport.name)}</option>`).join("");
		$("#lstSports").append(options);
	}

	async function loadTalents() {
		const response = await frappe.call({ method: "asc_brochure.brochure.api.get_all_talents" });
		talents = response.message || [];
		applyFilters();
	}

	function applyFilters() {
		const name = String($("#talentName").val() || "").trim().toLowerCase();
		const sport = $("#lstSports").val();
		filtered = talents.filter((talent) => (!name || String(talent.talent_name || "").toLowerCase().includes(name)) && (!sport || talent.sport === sport));
		currentPage = 1;
		render();
	}

	function render() {
		const start = (currentPage - 1) * pageSize;
		const items = filtered.slice(start, start + pageSize);
		$("#talentsBody").html(items.length ? items.map((talent, index) => {
			const image = talent.headshot ? `<img class="talent-image" src="${escapeHtml(talent.headshot)}" alt="${escapeHtml(talent.talent_name)}">` : '<div class="talent-image"></div>';
			return `<tr class="even pointer"><td>${start + index + 1}</td><td>${image}</td><td>${escapeHtml(talent.talent_name)}</td><td>${escapeHtml(sportLabel(talent.sport))}</td><td>${escapeHtml(dateTime(talent.creation))}</td><td>${escapeHtml(dateTime(talent.modified))}</td><td class="last"><a data-edit="${escapeHtml(talent.name)}">Update</a> | <a data-delete="${escapeHtml(talent.name)}">Delete</a></td></tr>`;
		}).join("") : '<tr><td colspan="7" class="text-muted">No talents found.</td></tr>');
		renderPagination();
	}

	function sportLabel(name) { const sport = sports.find((item) => item.name === name); return sport ? (sport.sport_name || sport.name) : name; }
	function renderPagination() {
		const total = Math.ceil(filtered.length / pageSize);
		if (total <= 1) return $("#talentsPagination").empty();
		let html = '<ul class="pagination"><li><button data-page="prev" ' + (currentPage === 1 ? "disabled" : "") + '>Previous</button></li>';
		for (let number = 1; number <= total; number += 1) html += `<li><button data-page="${number}" class="${number === currentPage ? "active" : ""}">${number}</button></li>`;
		html += `<li><button data-page="next" ${currentPage === total ? "disabled" : ""}>Next</button></li></ul>`;
		$("#talentsPagination").html(html);
	}

	function openTalentDialog(name) {
		const editing = Boolean(name);
		const dialog = new frappe.ui.Dialog({
			title: editing ? __("Update Talent") : __("Add New Talent"),
			fields: [
				{ fieldname: "talent_name", label: __("Name"), fieldtype: "Data", reqd: 1 },
				{ fieldname: "sport", label: __("Sports"), fieldtype: "Select", options: [""].concat(sports.map((sport) => sport.name)).join("\n"), reqd: 1 },
				{ fieldname: "headshot", label: __("Image"), fieldtype: "Attach Image" },
				{ fieldname: "active", label: __("Active"), fieldtype: "Check", default: 1 },
				{ fieldname: "bio", label: __("Description"), fieldtype: "Text" },
				{ fieldname: "bio_short", label: __("Short Description"), fieldtype: "Text" },
			],
			primary_action_label: editing ? __("Update") : __("Save"),
			primary_action: async (values) => {
				const doc = Object.assign({ doctype: "Talent" }, values, editing ? { name } : {});
				await frappe.call({ method: "frappe.client.save", args: { doc } });
				dialog.hide(); frappe.show_alert({ message: __("Talent saved"), indicator: "green" }); await loadTalents();
			},
		});
		if (editing) frappe.db.get_doc("Talent", name).then((doc) => { dialog.set_values(doc); dialog.show(); }); else dialog.show();
	}

	root.on("click", "[data-action=search]", applyFilters);
	root.on("click", "[data-action=clear]", () => { $("#talentName").val(""); $("#lstSports").val(""); applyFilters(); });
	root.on("click", "[data-action=add]", () => openTalentDialog());
	root.on("click", "[data-edit]", function () { openTalentDialog($(this).attr("data-edit")); });
	root.on("click", "[data-delete]", function () { const name = $(this).attr("data-delete"); frappe.confirm(__("Are you sure you want to delete this talent?"), async () => { await frappe.call({ method: "frappe.client.delete", args: { doctype: "Talent", name } }); frappe.show_alert({ message: __("Talent deleted"), indicator: "green" }); await loadTalents(); }); });
	root.on("click", "[data-page]", function () { const pageValue = $(this).attr("data-page"); const total = Math.ceil(filtered.length / pageSize); currentPage = pageValue === "prev" ? currentPage - 1 : pageValue === "next" ? currentPage + 1 : Number(pageValue); currentPage = Math.max(1, Math.min(total, currentPage)); render(); });
	root.on("keydown", "#talentName", (event) => { if (event.key === "Enter") applyFilters(); });
	Promise.all([loadSports(), loadTalents()]).catch((error) => frappe.msgprint(error.message || __("Unable to load talents.")));
};
