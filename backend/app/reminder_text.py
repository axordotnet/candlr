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
        if days:
            body += " C'est le moment de penser au cadeau."
        return (f"À préparer : {kind}" if days else f"Rappel : {kind}"), body

    day = f"{_MONTHS['en'][occurrence.month - 1]} {occurrence.day}"
    when = "today" if days == 0 else f"tomorrow ({day})" if days == 1 else f"in {days} days ({day})"
    if is_birthday:
        body = f"{name} turns {since[0]} {when}."
    else:
        body = f"{name}'s {kind.lower()} is {when}" + (f" ({_count(*since, 'en')})." if since else ".")
    if days:
        body += " Time to plan a gift."
    return (f"{kind} coming up" if days else f"{kind} reminder"), body
