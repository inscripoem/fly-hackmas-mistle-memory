(() => {
  "use strict";

  const tellForm = document.getElementById("tell-form");
  const tellText = document.getElementById("tell-text");
  const tellReply = document.getElementById("tell-reply");
  const askForm = document.getElementById("ask-form");
  const askText = document.getElementById("ask-text");
  const askReply = document.getElementById("ask-reply");
  const askEvidence = document.getElementById("ask-evidence");
  const bookList = document.getElementById("book-list");
  const bookNote = document.getElementById("book-note");
  const rerouteList = document.getElementById("reroute-list");

  const modal = document.getElementById("conflict-modal");
  const conflictOld = document.getElementById("conflict-old");
  const conflictOldMeta = document.getElementById("conflict-old-meta");
  const conflictNew = document.getElementById("conflict-new");
  const conflictQuestion = document.getElementById("conflict-question");
  const conflictResult = document.getElementById("conflict-result");
  const replaceButton = document.getElementById("conflict-replace");
  const bothButton = document.getElementById("conflict-both");
  const closeButton = document.getElementById("conflict-close");

  const sleighAlert = document.getElementById("sleigh-alert");
  const sleighCopy = document.getElementById("sleigh-copy");
  const sleighCandidateText = document.getElementById("sleigh-candidate-text");
  const sleighCandidateMeta = document.getElementById("sleigh-candidate-meta");
  const sleighResult = document.getElementById("sleigh-result");
  const rerouteButton = document.getElementById("sleigh-reroute");
  const skipButton = document.getElementById("sleigh-skip");

  const printerOverlay = document.getElementById("label-printer");
  const labelPaper = document.getElementById("label-paper");
  const labelItem = document.getElementById("label-item");
  const labelFrom = document.getElementById("label-from");
  const labelTo = document.getElementById("label-to");
  const labelReason = document.getElementById("label-reason");
  const labelStatus = document.getElementById("label-status");
  const labelClose = document.getElementById("label-close");

  let pendingConflict = null;
  let pendingReroute = null;

  async function api(path, body) {
    const options = body === undefined
      ? { method: "GET" }
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        };
    const response = await fetch(path, options);
    const data = await response.json().catch(() => ({ ok: false, error: "bad JSON" }));
    if (!response.ok) {
      throw new Error(data.error || `HTTP ${response.status}`);
    }
    return data;
  }

  function showReply(node, text, isError) {
    node.textContent = text;
    node.classList.toggle("error", Boolean(isError));
  }

  function renderBook(entries) {
    bookList.textContent = "";
    if (!entries.length) {
      const li = document.createElement("li");
      li.textContent = "The Big Red Book is empty. Tell Santa something!";
      bookList.appendChild(li);
      return;
    }
    for (const entry of entries) {
      const li = document.createElement("li");
      const badge = document.createElement("span");
      badge.className = `badge ${entry.kind || "nice"}`;
      badge.textContent = entry.kind || "note";
      li.appendChild(badge);

      const who = document.createElement("strong");
      who.textContent = `${entry.person || "you"}: `;
      li.appendChild(who);

      const text = document.createElement("span");
      text.textContent = entry.text || "";
      li.appendChild(text);

      const meta = document.createElement("span");
      meta.className = "meta";
      meta.textContent = entry.created_at || "";
      li.appendChild(meta);

      bookList.appendChild(li);
    }
  }

  function renderReroutes(reroutes) {
    rerouteList.textContent = "";
    if (!reroutes.length) {
      const li = document.createElement("li");
      li.textContent = "No re-routed gifts yet.";
      rerouteList.appendChild(li);
      return;
    }
    for (const item of reroutes) {
      const li = document.createElement("li");
      const route = document.createElement("strong");
      route.textContent = `${item.from_person || "?"} -> ${item.to_person || "?"}: `;
      li.appendChild(route);

      const text = document.createElement("span");
      text.textContent = item.old_text || "";
      li.appendChild(text);

      const meta = document.createElement("span");
      meta.className = "meta";
      meta.textContent = `${item.created_at || ""} · now on its way to ${item.to_person || "someone"}`;
      li.appendChild(meta);

      rerouteList.appendChild(li);
    }
  }

  async function refreshBook() {
    try {
      const data = await api("/api/list");
      renderBook(data.entries || []);
      renderReroutes(data.reroutes || []);
      bookNote.textContent = "";
    } catch (error) {
      bookNote.textContent = "Could not reach the North Pole — showing the last known list.";
    }
  }

  function renderEvidence(matches) {
    askEvidence.textContent = "";
    if (!matches.length) {
      return;
    }
    const title = document.createElement("div");
    title.className = "evidence-title";
    title.textContent = "Retrieved through the Pinecone connector:";
    askEvidence.appendChild(title);

    for (const match of matches) {
      const row = document.createElement("div");
      row.className = "evidence-item";

      const badge = document.createElement("span");
      badge.className = `badge ${match.kind || "note"}`;
      badge.textContent = match.kind || "note";
      row.appendChild(badge);

      const who = document.createElement("strong");
      who.textContent = `${match.person || "someone"}: `;
      row.appendChild(who);

      const text = document.createElement("span");
      text.textContent = match.text || "";
      row.appendChild(text);

      const meta = document.createElement("span");
      meta.className = "meta";
      const source = match.source === "pinecone" ? "Pinecone" : "Sprite disk fallback";
      const score = typeof match._score === "number" ? ` · score ${match._score.toFixed(2)}` : "";
      meta.textContent = `${match.created_at || ""} · source: ${source}${score}`;
      row.appendChild(meta);

      askEvidence.appendChild(row);
    }
  }

  function closeConflict() {
    modal.classList.add("hidden");
    pendingConflict = null;
  }

  function openConflict(conflict, record) {
    pendingConflict = {
      newId: record._id,
      oldId: conflict._id,
      oldText: conflict.text || "",
      newText: record.text || "",
      newPerson: record.person || "Someone",
      source: conflict.source || "pinecone",
    };
    conflictOld.textContent = conflict.text || "";
    const sourceLabel = conflict.source === "pinecone"
      ? "Pinecone retrieval"
      : "Sprite disk fallback";
    conflictOldMeta.textContent = `${conflict.created_at || "unknown date"} · source: ${sourceLabel}`;
    conflictNew.textContent = record.text || "";
    conflictQuestion.textContent = `Is "${record.text}" an update to the old wish, or a second wish?`;
    conflictResult.textContent = "";
    replaceButton.disabled = false;
    bothButton.disabled = false;
    modal.classList.remove("hidden");
  }

  function closeSleighAlert() {
    sleighAlert.classList.add("hidden");
    pendingReroute = null;
  }

  function openSleighAlert(candidate, conflict) {
    pendingReroute = {
      oldId: conflict.oldId,
      oldText: conflict.oldText,
      toId: candidate._id,
      toText: candidate.text,
      toPerson: candidate.person || "someone",
    };
    sleighCopy.textContent =
      `${conflict.newPerson || "Someone"} changed their mind — but "${conflict.oldText}" ` +
      "is already wrapped and loaded on the sleigh! Santa searched the Big Red Book for " +
      "another child who still wants it.";
    sleighCandidateText.textContent = candidate.text || "";
    sleighCandidateMeta.textContent =
      `${candidate.created_at || "unknown date"} · source: Pinecone retrieval`;
    sleighResult.textContent = "";
    rerouteButton.disabled = false;
    skipButton.disabled = false;
    sleighAlert.classList.remove("hidden");
  }

  function showPrinter(reroute) {
    labelItem.textContent = reroute.old_text || "";
    labelFrom.textContent = reroute.from_person || "";
    labelTo.textContent = reroute.to_person || "";
    labelReason.textContent = "Changed their mind";
    labelStatus.textContent = "Saved to the Big Red Book";
    labelPaper.style.animation = "none";
    void labelPaper.offsetWidth;
    labelPaper.style.animation = "";
    printerOverlay.classList.remove("hidden");
  }

  function closePrinter() {
    printerOverlay.classList.add("hidden");
  }

  async function resolveConflict(action) {
    if (!pendingConflict) {
      return;
    }
    const conflict = { ...pendingConflict };
    replaceButton.disabled = true;
    bothButton.disabled = true;
    try {
      const data = await api("/api/resolve", {
        new_id: conflict.newId,
        old_id: conflict.oldId,
        action,
        old_text: action === "replace" ? conflict.oldText : undefined,
      });
      showReply(tellReply, data.reply || "(no reply)", !data.ok);
      if (data.ok) {
        closeConflict();
        await refreshBook();
        const candidates = data.reroute_candidates || [];
        if (action === "replace" && candidates.length) {
          openSleighAlert(candidates[0], conflict);
        }
      } else {
        conflictResult.textContent = data.reply || "The elves could not do that.";
        replaceButton.disabled = false;
        bothButton.disabled = false;
      }
    } catch (error) {
      conflictResult.textContent = `ERROR: ${error.message}`;
      replaceButton.disabled = false;
      bothButton.disabled = false;
    }
  }

  async function rerouteGift() {
    if (!pendingReroute) {
      return;
    }
    const pending = { ...pendingReroute };
    rerouteButton.disabled = true;
    skipButton.disabled = true;
    try {
      const data = await api("/api/reroute", {
        old_id: pending.oldId,
        old_text: pending.oldText,
        to_id: pending.toId,
        to_text: pending.toText,
        to_person: pending.toPerson,
      });
      if (data.ok) {
        showReply(tellReply, data.reply || "(no reply)", false);
        closeSleighAlert();
        showPrinter(data.reroute || pending);
        await refreshBook();
      } else {
        sleighResult.textContent = data.reply || "The elves could not re-route that gift.";
        rerouteButton.disabled = false;
        skipButton.disabled = false;
      }
    } catch (error) {
      sleighResult.textContent = `ERROR: ${error.message}`;
      rerouteButton.disabled = false;
      skipButton.disabled = false;
    }
  }

  function skipReroute() {
    closeSleighAlert();
    showReply(tellReply, "The sleigh keeps the gift for now. Maybe someone else will ask for it later!", false);
  }

  document.querySelectorAll(".sample").forEach((button) => {
    button.addEventListener("click", () => {
      tellText.value = button.dataset.text || "";
      tellText.focus();
    });
  });

  replaceButton.addEventListener("click", () => resolveConflict("replace"));
  bothButton.addEventListener("click", () => resolveConflict("both"));
  closeButton.addEventListener("click", closeConflict);
  rerouteButton.addEventListener("click", rerouteGift);
  skipButton.addEventListener("click", skipReroute);
  labelClose.addEventListener("click", closePrinter);
  modal.addEventListener("click", (event) => {
    if (event.target === modal) {
      closeConflict();
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") {
      return;
    }
    if (!printerOverlay.classList.contains("hidden")) {
      closePrinter();
    } else if (!modal.classList.contains("hidden")) {
      closeConflict();
    }
  });

  tellForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = tellText.value.trim();
    if (!text) {
      showReply(tellReply, "Santa needs words, not silence!", true);
      return;
    }
    const button = tellForm.querySelector("button");
    button.disabled = true;
    showReply(tellReply, "Sending a letter up the chimney...", false);
    try {
      const data = await api("/api/tell", { text });
      let reply = data.reply || "(no reply)";
      if (data.ok && data.state_saved === false) {
        reply += "\n(Note: the Big Red Book on the Sprite disk could not be saved.)";
      }
      showReply(tellReply, reply, !data.ok);
      if (data.ok) {
        if (tellText.value.trim() === text) {
          tellText.value = "";
        }
        await refreshBook();
        if (data.conflict) {
          openConflict(data.conflict, data.record);
        }
      }
    } catch (error) {
      showReply(tellReply, `ERROR: ${error.message}`, true);
    } finally {
      button.disabled = false;
    }
  });

  askForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const question = askText.value.trim();
    if (!question) {
      showReply(askReply, "Ask Santa a question first!", true);
      return;
    }
    const button = askForm.querySelector("button");
    button.disabled = true;
    showReply(askReply, "Shaking the crystal snow globe...", false);
    askEvidence.textContent = "";
    try {
      const data = await api("/api/ask", { question });
      showReply(askReply, data.reply || "(no reply)", !data.ok);
      renderEvidence(data.matches || []);
    } catch (error) {
      showReply(askReply, `ERROR: ${error.message}`, true);
    } finally {
      button.disabled = false;
    }
  });

  refreshBook();
})();
