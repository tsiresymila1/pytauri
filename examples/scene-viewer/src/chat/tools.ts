// What the agent does, in words: while it does it, and once it is done.
const WORDS: Record<string, [string, string]> = {
  make_building: ["Making the building", "Made the building"],
  change_building: ["Changing the building", "Changed the building"],
  read_design: ["Reading the design", "Read the design"],
  describe: ["Looking at what is open", "Looked at what is open"],
  state: ["Looking at the view", "Looked at the view"],
  elements: ["Listing the elements", "Listed the elements"],
  properties: ["Reading properties", "Read properties"],
  library: ["Opening the library", "Opened the library"],
  picture: ["Taking a picture", "Took a picture"],
  pictures: ["Taking pictures", "Took pictures"],
  look: ["Moving the view", "Moved the view"],
  add_objects: ["Adding objects", "Added objects"],
  objects: ["Listing the objects", "Listed the objects"],
  change_object: ["Changing an object", "Changed an object"],
  remove_objects: ["Removing objects", "Removed objects"],
  change_elements: ["Changing elements", "Changed elements"],
  restore_elements: ["Putting elements back", "Put elements back"],
  copy: ["Making a copy", "Made a copy"],
  paint: ["Painting", "Painted"],
  sky: ["Setting the sky", "Set the sky"],
  surroundings: ["Building the street", "Built the street"],
  show: ["Choosing what is visible", "Chose what is visible"],
  select: ["Selecting", "Selected"],
  cut: ["Cutting the building", "Cut the building"],
  style: ["Setting the look", "Set the look"],
  check: ["Checking the project", "Checked the project"],
  schedule: ["Counting", "Counted"],
  measure: ["Measuring", "Measured"],
  walk: ["Going on foot", "Went on foot"],
  record: ["Recording", "Recorded"],
  render: ["Making a realistic picture", "Made a realistic picture"],
  save: ["Saving", "Saved"],
  save_film: ["Making the film", "Made the film"],
  film_visit: ["Filming the visit", "Filmed the visit"],
  open_file: ["Opening the file", "Opened the file"],
  open_other: ["Opening the building", "Opened the building"],
  read_attachment: ["Reading the file", "Read the file"],
  read_skill: ["Reading a skill", "Read a skill"],
  Skill: ["Reading a skill", "Read a skill"],
  skill: ["Reading a skill", "Read a skill"],
  undo: ["Undoing", "Undid"],
  redo: ["Redoing", "Did it again"],
};

export function wordsOf(tool: string, done: boolean): string {
  const words = WORDS[tool];
  if (words) return words[Number(done)];
  const plain = tool.replaceAll("_", " ");
  return plain.charAt(0).toUpperCase() + plain.slice(1);
}

/** The one thing that says which: a name, a view, a file. */
export function subjectOf(given: Record<string, unknown> | null): string {
  const { design, shots, view, storey, skill, name, id, file, path, finish, weather, what } =
    given ?? {};
  const inside = (design as { name?: unknown } | undefined)?.name;
  if (Array.isArray(shots)) return `${shots.length}`;
  const first = [inside, skill, storey, view, file, finish, weather, what, name, id, path].find(
    (value) => typeof value === "string" && value,
  ) as string | undefined;
  const parts = (first ?? "").split(/[\\/]/);
  const last = parts.at(-1) ?? "";
  return last === "SKILL.md" ? (parts.at(-2) ?? last) : last;
}
