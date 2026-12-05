const city = document.querySelector("#city");
const feed = document.querySelector("#feed-url");
const apple = document.querySelector("#apple-subscribe");
const copy = document.querySelector("#copy-link");
const feedback = document.querySelector("#copy-feedback");
const empty = document.querySelector("#empty-events");
const events = [...document.querySelectorAll("#events .event")];

function showCalendar() {
  const option = city.selectedOptions[0];
  feed.value = option.dataset.url;
  apple.href = feed.value.replace(/^https?:/, "webcal:");
  feedback.textContent = "";

  const now = Date.now();
  for (const event of events) {
    const matches = city.value === "all" || event.dataset.city === city.value;
    event.hidden = !matches || Date.parse(event.dataset.until) <= now;
  }
  empty.hidden = events.some((event) => !event.hidden);
  empty.textContent = city.value === "all"
    ? "No upcoming BioBeer dates have been announced."
    : `No upcoming BioBeer dates have been announced for ${option.textContent}.`;
}

const pageUrl = new URL(window.location.href);
const requested = pageUrl.searchParams.get("city");
if ([...city.options].some((option) => option.value === requested)) {
  city.value = requested;
}
showCalendar();
document.querySelector("#city-field").hidden = false;
copy.hidden = false;

city.addEventListener("change", () => {
  if (city.value === "all") {
    pageUrl.searchParams.delete("city");
  } else {
    pageUrl.searchParams.set("city", city.value);
  }
  window.history.replaceState(null, "", pageUrl);
  showCalendar();
});

copy.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(feed.value);
    feedback.textContent = "Calendar URL copied.";
  } catch {
    feed.focus();
    feed.select();
    feedback.textContent = "Calendar URL selected. Use your device’s Copy command.";
  }
});
