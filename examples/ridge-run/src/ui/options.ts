// The choices of the menu. Each field of its two forms has the name of a setting.
import type { Settings } from "../game/settings";
import { byId } from "./dom";

export class Options {
  private readonly forms = [byId<HTMLFormElement>("driving"), byId<HTMLFormElement>("options")];

  constructor(settings: Settings, onChange: (name: keyof Settings) => void) {
    this.show(settings);
    for (const form of this.forms) {
      form.oninput = (e) => {
        const { name, value } = e.target as HTMLSelectElement;
        Object.assign(settings, { [name]: value });
        onChange(name as keyof Settings);
      };
      form.onsubmit = (e) => e.preventDefault();
    }
  }

  show(settings: Settings) {
    for (const [name, value] of Object.entries(settings)) {
      const [field] = this.forms.flatMap(
        (form) => (form.elements.namedItem(name) as HTMLSelectElement | null) ?? [],
      );
      if (!field) continue;
      field.value = value;
      if (field.value !== value) Object.assign(settings, { [name]: field.value }); // an old choice
    }
  }
}
