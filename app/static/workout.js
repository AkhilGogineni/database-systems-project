// Workout logging page: every change is saved to the database with fetch()
// and the page updates in place, without a full reload.
const csrfToken = document.querySelector('meta[name="csrf-token"]').content;
const workoutId = document.getElementById("workout").dataset.workoutId;
const exercisesEl = document.getElementById("exercises");
const statusEl = document.getElementById("status");
const searchInput = document.getElementById("exercise-search");
const resultsEl = document.getElementById("search-results");

function showStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.className = "small " + (isError ? "error" : "muted");
}

async function postJson(url, body = {}) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({ error: "Unexpected server response." }));
  if (!res.ok) throw new Error(data.error || "Request failed.");
  return data;
}

function render(data) {
  if (data.html !== undefined) exercisesEl.innerHTML = data.html;
}

// Add set / delete set / remove exercise buttons
exercisesEl.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-action]");
  if (!button) return;
  if (button.dataset.confirm && !confirm(button.dataset.confirm)) return;
  try {
    render(await postJson(button.dataset.url));
    showStatus("Saved");
  } catch (err) {
    showStatus(err.message, true);
  }
});

// Editing any field in a set row saves that row
exercisesEl.addEventListener("change", async (event) => {
  const row = event.target.closest(".set-row");
  if (!row) return;
  const body = {};
  row.querySelectorAll("[name]").forEach((input) => {
    body[input.name] = input.type === "checkbox" ? input.checked : input.value;
  });
  try {
    await postJson(row.dataset.url, body);
    row.classList.toggle("done", body.completed);
    showStatus("Saved");
  } catch (err) {
    showStatus(err.message, true);
    if (event.target.type === "checkbox") event.target.checked = !event.target.checked;
  }
});

// Exercise search: results are shown without leaving the page
document.getElementById("search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  runSearch();
});

async function runSearch() {
  const term = searchInput.value.trim();
  resultsEl.innerHTML = "";
  if (term.length < 2) {
    resultsEl.innerHTML = '<li class="muted">Type at least 2 letters</li>';
    return;
  }
  const res = await fetch(`/api/exercises/search?q=${encodeURIComponent(term)}`);
  const data = await res.json();
  if (!data.results.length) {
    resultsEl.innerHTML = '<li class="muted">No matches</li>';
    return;
  }
  for (const ex of data.results) {
    const li = document.createElement("li");
    const label = document.createElement("span");
    label.textContent = `${ex.name} · ${ex.primary_muscle}${ex.equipment ? " · " + ex.equipment : ""}`;
    const add = document.createElement("button");
    add.className = "small";
    add.textContent = "Add";
    add.addEventListener("click", () => addExercise(ex.exercise_id));
    li.append(label, add);
    resultsEl.append(li);
  }
}

async function addExercise(exerciseId) {
  try {
    render(await postJson(`/api/workouts/${workoutId}/exercises`, { exercise_id: exerciseId }));
    searchInput.value = "";
    resultsEl.innerHTML = "";
    showStatus("Exercise added");
  } catch (err) {
    showStatus(err.message, true);
  }
}
