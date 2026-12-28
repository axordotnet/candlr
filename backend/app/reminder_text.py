"""Wording of reminders, in the account's language (English unless French)."""
from .events_logic import elapsed

_MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
           "novembre", "décembre"],
}
_FR_UNITS = {"day": ("jour", "jours"), "week": ("semaine", "semaines"), "month": ("mois", "mois"), "year": ("an", "ans")}
# The seeded types keep their English names in the database until renamed.
_FR_TYPES = {"birthday": "Anniversaire", "anniversary": "Anniversaire de mariage"}
_BIRTHDAYS = {"en": {"birthday"}, "fr": {"birthday", "anniversaire", "anniversaire de naissance"}}


def calendar_title(name, kind, language="en"):
    """How a date is called in the calendar feed."""
    if language == "fr":
        return f"{_FR_TYPES.get(kind.lower(), kind)} : {name}"
    return f"{name}'s {kind}"


def _count(count, unit, language):
    if language == "fr":
        return f"{count} {_FR_UNITS[unit][0 if count == 1 else 1]}"
    return f"{count} {unit if count == 1 else unit + 's'}"


def _elapsed(event, on):
    """How long the date has been running by `on`: (count, unit), or None."""
    if not event.year_known or event.year is None:
        return None
    event_type = event.event_type
    if (event_type.interval, event_type.unit) == (1, "year"):
        count, unit = on.year - event.year, "year"
    else:
        count, unit = elapsed(event.month, event.day, event.year, event_type.unit, on), event_type.unit
    return (count, unit) if count > 0 else None


_MAX_IDEAS = 5
_PREPARATION = {
    "en": {"plan": "Time to plan a gift.", "ready": "Gift ready: {gifts}.", "bring": "Gift to give: {gifts}.",
           "ideas": "Gift ideas:", "more": "- and {count} more", "message": "Your prepared message:"},
    "fr": {"plan": "C'est le moment de penser au cadeau.", "ready": "Cadeau prêt : {gifts}.",
           "bring": "Cadeau à offrir : {gifts}.", "ideas": "Idées cadeaux :", "more": "- et {count} de plus",
           "message": "Votre message préparé :"},
}


def _price(cents, language):
    amount = f"{cents // 100}" if cents % 100 == 0 else f"{cents / 100:.2f}"
    return f"{amount.replace('.', ',')} €" if language == "fr" else f"€{amount}"


def preparation_text(event, today, advance, language="en"):
    """What the owner prepared: the gift in both reminders, the ideas ahead of
    the day, and the message on the day itself."""
    texts = _PREPARATION[language]
    bought = [g.idea for g in event.person.gifts if g.status == "bought" and event.still_ahead(g.status_date, today)]
    lines = []
    if advance:
        if bought:
            lines.append(texts["ready"].format(gifts=", ".join(bought)))
        else:
            lines.append(texts["plan"])
            ideas = [g for g in event.person.gifts if g.status == "idea"]
            if ideas:
                lines += ["", texts["ideas"]]
                for gift in ideas[:_MAX_IDEAS]:
                    price = f" ({_price(gift.price_cents, language)})" if gift.price_cents is not None else ""
                    lines.append(f"- {gift.idea}{price}" + (f" {gift.link}" if gift.link else ""))
                if len(ideas) > _MAX_IDEAS:
                    lines.append(texts["more"].format(count=len(ideas) - _MAX_IDEAS))
        return lines
    if bought:
        lines.append(texts["bring"].format(gifts=", ".join(bought)))
    if event.message and event.still_ahead(event.message_date, today):
        lines += ["", texts["message"], event.message]
    return lines


def _with_preparation(body, event, today, advance, language):
    lines = preparation_text(event, today, advance, language)
    if lines and lines[0]:
        body += " " + lines.pop(0)
    return "\n".join([body, *lines])


def reminder_text(event, occurrence, today, language="en"):
    """(title, body) for an occurrence that is today or still to come."""
    language = "fr" if language == "fr" else "en"
    name, kind = event.person.name, event.event_type.name
    days = (occurrence - today).days
    since = _elapsed(event, occurrence)
    yearly = (event.event_type.interval, event.event_type.unit) == (1, "year")
    is_birthday = yearly and since and kind.lower() in _BIRTHDAYS[language]

    if language == "fr":
        kind = _FR_TYPES.get(kind.lower(), kind)
        day = f"{'1er' if occurrence.day == 1 else occurrence.day} {_MONTHS['fr'][occurrence.month - 1]}"
        when = "aujourd'hui" if days == 0 else f"demain ({day})" if days == 1 else f"dans {days} jours ({day})"
        if is_birthday:
            body = f"{name} fête ses {_count(*since, 'fr')} {when}."
        else:
            body = f"{name} : {kind}, {when}" + (f", {_count(*since, 'fr')}." if since else ".")
        body = _with_preparation(body, event, today, days > 0, "fr")
        return (f"À préparer : {kind}" if days else f"Rappel : {kind}"), body

    day = f"{_MONTHS['en'][occurrence.month - 1]} {occurrence.day}"
    when = "today" if days == 0 else f"tomorrow ({day})" if days == 1 else f"in {days} days ({day})"
    if is_birthday:
        body = f"{name} turns {since[0]} {when}."
    else:
        body = f"{name}'s {kind.lower()} is {when}" + (f" ({_count(*since, 'en')})." if since else ".")
    body = _with_preparation(body, event, today, days > 0, "en")
    return (f"{kind} coming up" if days else f"{kind} reminder"), body
