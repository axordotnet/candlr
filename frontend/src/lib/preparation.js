// The "getting ready" part of the detail sheet: gifts on the card, and a
// prepared message on each date. Both save on their own, right from the sheet.
import { escapeHtml } from "./avatar.js";
import { errorDetail } from "./apiError";
import { copyText } from "./shares.js";
import { showToast } from "./toast.js";
import * as m from "../paraglide/messages.js";
import { getLocale } from "../paraglide/runtime.js";

export function formatPrice(cents) {
  return new Intl.NumberFormat(getLocale(), {
    style: "currency", currency: "EUR", minimumFractionDigits: cents % 100 ? 2 : 0,
  }).format(cents / 100);
}

// "24,90" or "24.90" to 2490; null when empty, NaN when it isn't a price.
export function parsePrice(text) {
  const value = text.replace(/[\s€]/g, "").replace(",", ".");
  if (!value) return null;
  return /^\d{1,7}(\.\d{1,2})?$/.test(value) ? Math.round(Number(value) * 100) : NaN;
}

const statusLabel = (status) => ({ idea: m.gifts_status_idea, bought: m.gifts_status_bought, given: m.gifts_status_given })[status]();
const smallButton = "btn-ghost text-[13px] font-medium px-2 py-1.5";

export function messageHtml(event) {
  if (!event.message_ready) {
    // Last time's message is worth seeing, but it no longer goes out.
    const previous = event.message
      ? `<p class="text-xs text-zinc-500 dark:text-zinc-400 mt-1">${escapeHtml(m.message_previous())}</p>
         <p class="text-xs text-zinc-500 dark:text-zinc-400 whitespace-pre-line">${escapeHtml(event.message)}</p>`
      : "";
    return `<div class="mt-2 pt-2 border-t" data-message-block="${event.id}">
      <button type="button" class="${smallButton} -ml-2" data-write-message="${event.id}">${escapeHtml(m.message_write())}</button>${previous}</div>`;
  }
  return `<div class="mt-2 pt-2 border-t" data-message-block="${event.id}">
    <div class="text-xs font-medium text-zinc-500 dark:text-zinc-400">${escapeHtml(m.message_title())}</div>
    <p class="text-sm whitespace-pre-line mt-1">${escapeHtml(event.message)}</p>
    <div class="flex gap-1 mt-1 -ml-2">
      <button type="button" class="${smallButton}" data-copy-message="${event.id}">${escapeHtml(m.common_copy())}</button>
      <button type="button" class="${smallButton}" data-write-message="${event.id}">${escapeHtml(m.person_edit())}</button>
    </div></div>`;
}

function messageFormHtml(event) {
  const id = `message-text-${event.id}`;
  return `<form data-message-form="${event.id}">
    <label class="label" for="${id}">${escapeHtml(m.message_title())}</label>
    <textarea id="${id}" class="input" rows="4" maxlength="1000">${event.message_ready ? escapeHtml(event.message) : ""}</textarea>
    <p class="text-xs text-zinc-500 dark:text-zinc-400 mt-1">${escapeHtml(m.message_hint())}</p>
    <div class="flex gap-2 justify-end mt-2">
      <button type="button" class="btn-secondary" data-cancel>${escapeHtml(m.common_cancel())}</button>
      <button type="submit" class="btn-primary">${escapeHtml(m.events_save())}</button>
    </div></form>`;
}

function giftRowHtml(gift) {
  const name = gift.link
    ? `<a href="${escapeHtml(gift.link)}" target="_blank" rel="noopener noreferrer" class="underline underline-offset-2">${escapeHtml(gift.idea)}</a>`
    : escapeHtml(gift.idea);
  const details = [
    gift.price_cents === null ? "" : formatPrice(gift.price_cents),
    gift.status === "given" ? m.gifts_given_in({ year: gift.given_year }) : statusLabel(gift.status),
  ].filter(Boolean).join(" · ");
  const next = { idea: ["bought", m.gifts_mark_bought()], bought: ["given", m.gifts_mark_given()] }[gift.status];
  return `<li class="p-3 rounded-lg bg-stone-50 dark:bg-white/5 [overflow-wrap:anywhere]" data-gift="${gift.id}">
    <div class="text-sm font-medium">${name}</div>
    <div class="text-[13px] text-zinc-600 dark:text-zinc-300">${escapeHtml(details)}</div>
    <div class="flex flex-wrap gap-1 mt-1 -ml-2">
      ${next ? `<button type="button" class="${smallButton}" data-gift-status="${next[0]}">${escapeHtml(next[1])}</button>` : ""}
      <button type="button" class="${smallButton}" data-gift-edit>${escapeHtml(m.person_edit())}</button>
      <button type="button" class="${smallButton}" data-gift-delete>${escapeHtml(m.person_delete())}</button>
    </div></li>`;
}

function giftFormHtml(gift) {
  const option = (status) =>
    `<option value="${status}"${(gift?.status ?? "idea") === status ? " selected" : ""}>${escapeHtml(statusLabel(status))}</option>`;
  const price = gift?.price_cents == null ? "" : (gift.price_cents / 100).toFixed(gift.price_cents % 100 ? 2 : 0);
  return `<form class="p-3 rounded-lg border space-y-3" data-gift-form="${gift?.id ?? ""}" novalidate>
    <div><label class="label" for="gift-idea">${escapeHtml(m.gifts_idea())}</label>
      <input id="gift-idea" class="input" maxlength="200" autocomplete="off" value="${escapeHtml(gift?.idea ?? "")}" /></div>
    <div class="grid grid-cols-2 gap-3">
      <div><label class="label" for="gift-price">${escapeHtml(m.gifts_price())}</label>
        <input id="gift-price" class="input" inputmode="decimal" maxlength="12" autocomplete="off" value="${price}" /></div>
      <div><label class="label" for="gift-status">${escapeHtml(m.gifts_status())}</label>
        <select id="gift-status" class="input">${["idea", "bought", "given"].map(option).join("")}</select></div>
    </div>
    <div id="gift-year-field"><label class="label" for="gift-year">${escapeHtml(m.gifts_year())}</label>
      <input id="gift-year" class="input" type="number" inputmode="numeric" min="1900" max="2100" value="${gift?.given_year ?? new Date().getFullYear()}" /></div>
    <div><label class="label" for="gift-link">${escapeHtml(m.gifts_link())}</label>
      <input id="gift-link" class="input" type="url" maxlength="2000" autocomplete="off" placeholder="https://" value="${escapeHtml(gift?.link ?? "")}" /></div>
    <p class="hidden text-sm text-red-600 dark:text-red-400" role="alert" data-error></p>
    <div class="flex gap-2 justify-end">
      <button type="button" class="btn-secondary" data-cancel>${escapeHtml(m.common_cancel())}</button>
      <button type="submit" class="btn-primary">${escapeHtml(m.events_save())}</button>
    </div></form>`;
}

async function request(method, path, body) {
  const res = await fetch(`/api${path}`, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    throw new Error(errorDetail(await res.text(), m.common_something_went_wrong(), {
      idea: m.gifts_idea(), link: m.gifts_link(), given_year: m.gifts_year(), message: m.message_title(),
    }));
  }
  return res.json();
}

// `getPerson` returns the open card and `setPerson` stores the saved one. Each
// save only redraws its own part, so text being typed elsewhere is kept.
export function initPreparation({ giftsEl, eventsEl, getPerson, setPerson }) {
  function render() {
    const { gifts } = getPerson();
    const current = gifts.filter((gift) => gift.status !== "given");
    const given = gifts.filter((gift) => gift.status === "given").sort((a, b) => b.given_year - a.given_year);
    giftsEl.innerHTML = `
      <h3 class="text-sm font-semibold mb-2">${escapeHtml(m.gifts_title())}</h3>
      ${current.length ? `<ul class="space-y-2 mb-2">${current.map(giftRowHtml).join("")}</ul>` : ""}
      <div data-gift-add><button type="button" class="btn-secondary w-full text-sm" data-gift-new>${escapeHtml(m.gifts_add())}</button></div>
      ${given.length ? `<details class="mt-2"><summary class="text-[13px] text-zinc-600 dark:text-zinc-300 cursor-pointer py-2">${escapeHtml(m.gifts_already_given({ count: given.length }))}</summary><ul class="space-y-2 mt-1">${given.map(giftRowHtml).join("")}</ul></details>` : ""}`;
  }

  // A slow answer must not reopen or overwrite another card.
  async function save(method, path, body, redraw = render) {
    const personId = getPerson().id;
    const person = await request(method, path, body);
    if (getPerson()?.id !== personId) return;
    setPerson(person);
    redraw(person);
  }

  function openGiftForm(gift) {
    render();
    const slot = giftsEl.querySelector(gift ? `[data-gift="${gift.id}"]` : "[data-gift-add]");
    slot.closest("details")?.setAttribute("open", "");
    slot.innerHTML = giftFormHtml(gift);
    slot.className = "";
    const status = slot.querySelector("#gift-status");
    const syncYear = () => slot.querySelector("#gift-year-field").classList.toggle("hidden", status.value !== "given");
    status.addEventListener("change", syncYear);
    syncYear();
    slot.querySelector("#gift-idea").focus();
  }

  giftsEl.addEventListener("click", async (e) => {
    const button = e.target.closest("button");
    if (!button) return;
    if (button.hasAttribute("data-cancel")) return render();
    if (button.hasAttribute("data-gift-new")) return openGiftForm(null);
    const gift = getPerson().gifts.find((g) => g.id === Number(button.closest("[data-gift]")?.dataset.gift));
    if (!gift) return;
    if (button.hasAttribute("data-gift-edit")) {
      return openGiftForm(gift);
    }
    if (button.hasAttribute("data-gift-delete") && !button.dataset.confirming) {
      button.dataset.confirming = "true";
      button.textContent = m.common_click_again();
      return;
    }
    button.disabled = true;
    try {
      if (button.hasAttribute("data-gift-delete")) await save("DELETE", `/gifts/${gift.id}`);
      else if (button.dataset.giftStatus) {
        await save("PUT", `/gifts/${gift.id}`, {
          idea: gift.idea, price_cents: gift.price_cents, link: gift.link, status: button.dataset.giftStatus,
        });
      }
    } catch (err) {
      button.disabled = false;
      showToast(err.message, "error");
    }
  });

  giftsEl.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.target;
    const value = (id) => form.querySelector(`#${id}`).value.trim();
    const error = form.querySelector("[data-error]");
    const fail = (text) => { error.textContent = text; error.classList.remove("hidden"); };
    const price = parsePrice(value("gift-price"));
    if (!value("gift-idea")) return fail(m.gifts_idea_required());
    if (Number.isNaN(price)) return fail(m.gifts_price_invalid());
    const status = value("gift-status");
    const body = {
      idea: value("gift-idea"), price_cents: price, link: value("gift-link") || null, status,
      given_year: status === "given" ? Number(value("gift-year")) || null : null,
    };
    const submit = form.querySelector("[type=submit]");
    submit.disabled = true;
    try {
      if (form.dataset.giftForm) await save("PUT", `/gifts/${form.dataset.giftForm}`, body);
      else await save("POST", `/people/${getPerson().id}/gifts`, body);
    } catch (err) {
      submit.disabled = false;
      fail(err.message);
    }
  });

  eventsEl.addEventListener("click", async (e) => {
    const button = e.target.closest("[data-write-message], [data-copy-message], [data-message-form] [data-cancel]");
    if (!button) return;
    const block = button.closest("[data-message-block]");
    const event = getPerson().events.find((ev) => ev.id === Number(block.dataset.messageBlock));
    if (button.hasAttribute("data-cancel")) {
      block.outerHTML = messageHtml(event);
    } else if (button.hasAttribute("data-copy-message")) {
      if (await copyText(event.message)) showToast(m.common_copied());
      else showToast(m.message_copy_failed(), "error");
    } else {
      block.innerHTML = messageFormHtml(event);
      block.querySelector("textarea").focus();
    }
  });

  eventsEl.addEventListener("submit", async (e) => {
    const form = e.target.closest("[data-message-form]");
    if (!form) return;
    e.preventDefault();
    const submit = form.querySelector("[type=submit]");
    submit.disabled = true;
    try {
      await save("PUT", `/events/${form.dataset.messageForm}/message`, { message: form.querySelector("textarea").value }, (person) => {
        const event = person.events.find((ev) => ev.id === Number(form.dataset.messageForm));
        form.closest("[data-message-block]").outerHTML = messageHtml(event);
      });
    } catch (err) {
      submit.disabled = false;
      showToast(err.message, "error");
    }
  });

  return { render };
}
