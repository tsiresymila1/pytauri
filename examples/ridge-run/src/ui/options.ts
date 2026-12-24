// The options of the menu. Each field of the form has the name of a setting.
import type { Settings } from "../game/settings";
import { byId } from "./dom";

export class Options {
  private readonly form = byId<HTMLFormElement>("options");

  constructor(settings: Settings, onChange: (name: keyof Settings) => void) {
    this.show(settings);
    this.form.oninput = (e) => {
      const { name, value } = e.target as HTMLSelectElement;
      Object.assign(settings, { [name]: value });
      onChange(name as keyof Settings);
    };
    this.form.onsubmit = (e) => e.preventDefault();
  }

  show(settings: Settings) {
    for (const [name, value] of Object.entries(settings)) {
      const field = this.form.elements.namedItem(name) as HTMLSelectElement | null;
      if (!field) continue;
      field.value = value;
      if (field.value !== value) Object.assign(settings, { [name]: field.value }); // an old choice
    }
  }
}
