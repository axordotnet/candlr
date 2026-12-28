// Groups are plain names on the cards (family, friends, ...): one exists as
// long as a card uses it, so there is nothing to create or delete.
import { escapeHtml } from "./avatar.js";
import * as m from "../paraglide/messages.js";
import { getLocale } from "../paraglide/runtime.js";

export function groupNames(people) {
  return [...new Set(people.map((person) => person.group_name).filter(Boolean))]
    .sort((a, b) => a.localeCompare(b, getLocale()));
}

// Names in use first, then the usual ones that aren't in use yet.
export function groupSuggestions(names) {
  const known = new Set(names.map((name) => name.toLocaleLowerCase()));
  const usual = [m.groups_family(), m.groups_friends(), m.groups_acquaintances()];
  return [...names, ...usual.filter((name) => !known.has(name.toLocaleLowerCase()))];
}

export const chipClass = (on) =>
  `flex-shrink-0 text-sm px-3.5 py-2 rounded-full border transition-colors ${on
    ? "bg-zinc-900 text-white border-zinc-900 dark:bg-white dark:text-zinc-900 dark:border-white"
    : "hover:bg-zinc-50 dark:hover:bg-white/10"}`;

// A text field with the known names as one-tap choices. An empty field means
// no group.
export function fillGroupPicker(root, names, value) {
  const id = `${root.id}-input`;
  root.innerHTML = `<label class="label" for="${id}">${escapeHtml(m.groups_name())}</label>
    <input id="${id}" class="input" maxlength="50" autocomplete="off" placeholder="${escapeHtml(m.groups_none())}" />
    <div class="flex flex-wrap gap-2 mt-3"></div>`;
  const input = root.querySelector("input");
  const chips = root.querySelector("div");
  for (const name of groupSuggestions(names)) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.textContent = name;
    chip.addEventListener("click", () => {
      input.value = input.value === name ? "" : name;
      paint();
    });
    chips.append(chip);
  }
  function paint() {
    for (const chip of chips.children) {
      const on = chip.textContent === input.value.trim();
      chip.className = chipClass(on);
      chip.setAttribute("aria-pressed", String(on));
    }
  }
  input.value = value ?? "";
  input.addEventListener("input", paint);
  paint();
  return input;
}
