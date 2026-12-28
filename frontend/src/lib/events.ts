export type EventUnit = "day" | "week" | "month" | "year";
// How often dates of this type come around: every `interval` `unit`s.
export type EventType = { id: number; name: string; is_default: boolean; interval: number; unit: EventUnit };
export type EventOut = {
  id: number;
  event_type: EventType;
  month: number;
  day: number;
  year: number | null;
  year_known: boolean;
  notes: string | null;
  notify: boolean;
  advance_days: number | null;
  message: string | null;
  message_ready: boolean;
  days_until: number;
  days_since: number;
};
export type Gift = {
  id: number;
  idea: string;
  price_cents: number | null;
  link: string | null;
  status: "idea" | "bought" | "given";
  given_year: number | null;
};
export type Person = { id: number; name: string; address?: string | null; image_url: string | null; group_name: string | null; source?: string | null; events: EventOut[]; gifts: Gift[] };
