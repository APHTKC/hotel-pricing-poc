(function () {
  const labels = {
    zh: "官方房數",
    en: "Official room count",
    ja: "公式客室数",
  };

  function localizedRoomName(room) {
    if (lang === "zh") return room.name_zh || room.name_en || room.name_ja || "";
    if (lang === "ja") return room.name_ja || room.name_en || room.name_zh || "";
    return room.name_en || room.name_zh || room.name_ja || "";
  }

  const categoryLabels = {
    zh: ["官方房型大類房數", "房型大類", "下方細分房型以「—」表示官方未公布個別間數。", "官方來源"],
    en: ["Official room inventory by category", "Room category", "A dash in the room-type table means the hotel has not published an individual count.", "Official source"],
    ja: ["公式カテゴリー別客室数", "客室カテゴリー", "下の客室タイプ表の「—」は個別の室数が未公表であることを示します。", "公式資料"],
  };

  const datedCategoryLabels = {
    zh: ["開幕時房型大類房數", "開幕報導", "報導刊登於", "細分房型間數以現行官方資料為準。"],
    en: ["Opening-era room inventory by category", "Opening coverage", "Published", "Current individual room-type counts require hotel confirmation."],
    ja: ["開業時のカテゴリー別客室数", "開業時の報道", "掲載日", "現時点の個別客室タイプの室数はホテルにご確認ください。"],
  };

  function addCategoryInventory(profile, roomTable) {
    const inventory = profile.room_snapshot.inventory_by_category;
    if (!inventory?.categories?.length) return;

    let [title, category, note, source] = categoryLabels[lang] || categoryLabels.en;
    let countLabel = labels[lang] || labels.en;
    if (inventory.published_at || inventory.source_type === "dated_media") {
      const [datedTitle, datedSource, dateLabel, datedNote] = datedCategoryLabels[lang] || datedCategoryLabels.en;
      title = datedTitle;
      if (inventory.source_type === "dated_media") source = datedSource;
      note = `${dateLabel} ${esc(inventory.published_at)} · ${datedNote}`;
      countLabel = {zh: "間數", en: "Rooms", ja: "室数"}[lang];
    }
    const section = document.createElement("section");
    section.className = "room-inventory-summary";
    section.innerHTML = `<p><strong>${title}</strong></p>
      <div class="room-table"><table aria-label="${title}">
        <thead><tr><th scope="col">${category}</th><th scope="col" class="num">${countLabel}</th></tr></thead>
        <tbody>${inventory.categories.map((room) =>
          `<tr><th scope="row">${esc(localizedRoomName(room))}</th><td class="num">${room.room_count.toLocaleString(locale[lang])}</td></tr>`
        ).join("")}</tbody>
      </table></div>
      <p class="detail-meta">${note} <a href="${esc(inventory.source_url)}" target="_blank" rel="noopener noreferrer">${source} ↗</a></p>`;
    roomTable.before(section);
  }

  function addOfficialRoomCounts() {
    const table = document.querySelector("#detail .room-table table");
    const profile = profiles.get(selectedId);
    if (!table || !profile?.room_snapshot?.rooms) return;

    const counts = new Map(
      profile.room_snapshot.rooms
        .filter((room) => Number.isInteger(room.room_count) && room.room_count >= 0)
        .map((room) => [localizedRoomName(room).trim(), room.room_count]),
    );
    const headerRow = table.tHead?.rows?.[0];
    if (!headerRow || headerRow.querySelector("[data-official-room-count]")) return;

    const header = document.createElement("th");
    header.className = "num";
    header.dataset.officialRoomCount = "";
    header.textContent = labels[lang] || labels.en;
    headerRow.insertBefore(header, headerRow.cells[2] || null);
    const roomTable = table.closest(".room-table");
    addCategoryInventory(profile, roomTable);
    const snapshot = profile.room_snapshot;
    const evidence = snapshot.room_count_evidence;
    const note = snapshot[`count_note_${lang}`] || snapshot.count_note_en;
    if (evidence?.source_url && note && counts.size) {
      const caption = document.createElement("p");
      caption.className = "detail-meta official-room-inventory-note";
      const source = (categoryLabels[lang] || categoryLabels.en)[3];
      caption.innerHTML = `${esc(note)} <a href="${esc(evidence.source_url)}" target="_blank" rel="noopener noreferrer">${source} ↗</a>`;
      roomTable.after(caption);
    }

    [...table.tBodies[0].rows].forEach((row) => {
      const cell = document.createElement("td");
      cell.className = "num";
      const count = counts.get(row.cells[0]?.textContent.trim());
      cell.textContent = Number.isInteger(count) ? count.toLocaleString(locale[lang]) : "—";
      row.insertBefore(cell, row.cells[2] || null);
    });
  }

  const renderDetailWithoutRoomCounts = renderDetail;
  renderDetail = function () {
    renderDetailWithoutRoomCounts();
    addOfficialRoomCounts();
  };
})();
