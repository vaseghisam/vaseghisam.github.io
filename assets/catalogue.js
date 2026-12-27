(() => {
  const input = document.querySelector("#paper-search");
  const cards = [...document.querySelectorAll(".paper-card")];
  const buttons = [...document.querySelectorAll("[data-filter]")];
  const count = document.querySelector("#result-count");
  const empty = document.querySelector("#no-results");
  if (!input || !cards.length) return;

  let group = "all";
  function update() {
    const query = input.value.trim().toLocaleLowerCase();
    let shown = 0;
    for (const card of cards) {
      const match = (group === "all" || card.dataset.group === group) &&
        (!query || card.dataset.search.includes(query));
      card.hidden = !match;
      if (match) shown++;
    }
    count.textContent = shown === 1 ? "1 entry" : `${shown} entries`;
    empty.hidden = shown !== 0;
  }
  input.addEventListener("input", update);
  buttons.forEach(button => button.addEventListener("click", () => {
    group = button.dataset.filter;
    buttons.forEach(item => {
      const selected = item === button;
      item.classList.toggle("selected", selected);
      item.setAttribute("aria-pressed", String(selected));
    });
    update();
  }));
})();

// The static artwork remains available when scripting or animation is disabled.
(() => {
  const art = document.querySelector("#hero-art");
  const control = document.querySelector("#hero-motion");
  if (!art || !control || !art.dataset.animation) return;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const still = art.getAttribute("src");
  let playing = false;

  function setPlaying(next) {
    playing = next;
    art.src = playing ? art.dataset.animation : still;
    control.textContent = playing ? "Pause animation" : "Play animation";
  }
  control.addEventListener("click", () => setPlaying(!playing));
  const preferenceChanged = event => setPlaying(!event.matches);
  if (reducedMotion.addEventListener) reducedMotion.addEventListener("change", preferenceChanged);
  else if (reducedMotion.addListener) reducedMotion.addListener(preferenceChanged);
  setPlaying(!reducedMotion.matches);
  control.hidden = false;
})();
