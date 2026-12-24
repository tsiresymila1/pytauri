// What makes the controls feel alive: sliders that fill, a mark that slides to the choice.

/** The part of a slider that is on the left of its thumb is coloured. */
export function fill(slider: HTMLInputElement) {
  const { value, min, max } = slider;
  const part = (Number(value) - Number(min)) / (Number(max) - Number(min) || 1);
  slider.style.setProperty("--fill", `${part * 100}%`);
}

/** All the sliders, also those that come later. A double click puts one back. */
export function fillSliders() {
  addEventListener("input", (e) => {
    if (e.target instanceof HTMLInputElement && e.target.type === "range") fill(e.target);
  });
  addEventListener("dblclick", (e) => {
    const slider = e.target;
    if (!(slider instanceof HTMLInputElement) || slider.type !== "range") return;
    if (!slider.hasAttribute("value")) return; // it has no usual value
    slider.value = slider.defaultValue;
    for (const type of ["input", "change"])
      slider.dispatchEvent(new Event(type, { bubbles: true }));
  });
  for (const slider of document.querySelectorAll<HTMLInputElement>("input[type=range]"))
    fill(slider);
}

/** The coloured mark behind the chosen button slides from one to the next. */
export function slideMark(list: HTMLElement, chosen: HTMLElement | null) {
  let mark = list.querySelector<HTMLElement>(":scope > .mark");
  if (!mark) {
    mark = Object.assign(document.createElement("span"), { className: "mark" });
    list.prepend(mark);
  }
  mark.classList.toggle("none", !chosen);
  if (!chosen) return;
  const { offsetLeft, offsetTop, offsetWidth, offsetHeight } = chosen;
  mark.style.transform = `translate(${offsetLeft}px, ${offsetTop}px)`;
  Object.assign(mark.style, { width: `${offsetWidth}px`, height: `${offsetHeight}px` });
}
