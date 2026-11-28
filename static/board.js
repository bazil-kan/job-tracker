// Drag-and-drop for the Kanban board. Moving a card saves its new status to the server.

const columns = document.querySelectorAll(".board-column");
let dragged = null;

function updateCounts() {
  for (const column of columns) {
    column.querySelector(".count").textContent =
      column.querySelectorAll(".board-card").length;
  }
}

document.addEventListener("dragstart", (event) => {
  const card = event.target.closest(".board-card");
  if (!card) return;
  dragged = card;
  card.classList.add("dragging");
  event.dataTransfer.effectAllowed = "move";
  event.dataTransfer.setData("text/plain", card.dataset.id);
});

document.addEventListener("dragend", () => {
  if (dragged) dragged.classList.remove("dragging");
  dragged = null;
  columns.forEach((column) => column.classList.remove("drop-target"));
});

for (const column of columns) {
  column.addEventListener("dragover", (event) => {
    if (!dragged) return;
    event.preventDefault();
    column.classList.add("drop-target");
  });

  column.addEventListener("dragleave", (event) => {
    if (!column.contains(event.relatedTarget)) column.classList.remove("drop-target");
  });

  column.addEventListener("drop", async (event) => {
    event.preventDefault();
    column.classList.remove("drop-target");
    const card = dragged;
    if (!card) return;

    const fromColumn = card.closest(".board-column");
    if (fromColumn === column) return;

    // Move the card straight away so the board feels instant, then save.
    column.querySelector(".board-cards").prepend(card);
    updateCounts();

    try {
      const response = await fetch(`/api/jobs/${card.dataset.id}/status`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: column.dataset.status }),
      });
      if (!response.ok) throw new Error(`Server returned ${response.status}`);
      // A status change counts as an update, so the follow-up reminder no longer applies.
      card.querySelector(".follow-up")?.remove();
    } catch (error) {
      fromColumn.querySelector(".board-cards").prepend(card);
      updateCounts();
      alert("Couldn't save the new status. Please try again.");
    }
  });
}
