// The two built-in event types are stored under their English names. Show them
// in the interface language until the account renames them.
import * as m from "../paraglide/messages.js";

export function typeName(name) {
  if (name === "Birthday") return m.event_type_birthday();
  if (name === "Anniversary") return m.event_type_anniversary();
  return name;
}
