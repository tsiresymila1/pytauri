export const byId = <T extends Element = HTMLElement>(id: string) =>
  document.getElementById(id) as unknown as T;

/** The line at the bottom of the window. */
export const status = (text: string) => void (byId("status").textContent = text);

type Child = Node | string;

/** `h("li", { className: "row" }, "text")` */
export function h<K extends keyof HTMLElementTagNameMap>(
  name: K,
  properties: Partial<HTMLElementTagNameMap[K]> = {},
  ...children: Child[]
) {
  const element = document.createElement(name);
  Object.assign(element as object, properties);
  element.append(...children);
  return element;
}

export const button = (text: string, onclick: () => void) =>
  h("button", { type: "button", textContent: text, onclick });
