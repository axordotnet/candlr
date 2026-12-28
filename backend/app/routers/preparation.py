"""Getting ready for a date: gifts on a card, and the message to send that day.

Both are private to the card's owner. They only ever go out in the owner's own
reminders, never to the person the card is about."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_user
from ..events_logic import _today
from ..models import Gift, Person, User
from ..schemas import GiftInput, MessageInput, PersonOut
from .people import _get_event, _get_person

MAX_GIFTS_PER_CARD = 200

router = APIRouter(tags=["preparation"])


def _apply(gift: Gift, data: GiftInput) -> None:
    today = _today()
    if gift.status != data.status:
        gift.status_date = today
    for field, value in data.model_dump().items():
        setattr(gift, field, value)
    if data.status == "given":
        gift.given_year = data.given_year or today.year
    else:
        gift.given_year = None


def _get_gift(db: Session, user_id: int, gift_id: int) -> Gift:
    gift = db.query(Gift).join(Person).filter(Gift.id == gift_id, Person.user_id == user_id).first()
    if not gift:
        raise HTTPException(status_code=404, detail="Gift not found")
    return gift


@router.post("/people/{person_id}/gifts", response_model=PersonOut, status_code=201)
def add_gift(
    person_id: int, data: GiftInput, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    person = _get_person(db, current_user.id, person_id)
    if len(person.gifts) >= MAX_GIFTS_PER_CARD:
        raise HTTPException(status_code=400, detail="Too many gifts on this card")
    gift = Gift()
    _apply(gift, data)
    person.gifts.append(gift)
    db.commit()
    return _get_person(db, current_user.id, person_id)


@router.put("/gifts/{gift_id}", response_model=PersonOut)
def update_gift(
    gift_id: int, data: GiftInput, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    gift = _get_gift(db, current_user.id, gift_id)
    _apply(gift, data)
    db.commit()
    return _get_person(db, current_user.id, gift.person_id)


@router.delete("/gifts/{gift_id}", response_model=PersonOut)
def delete_gift(gift_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    gift = _get_gift(db, current_user.id, gift_id)
    person_id = gift.person_id
    db.delete(gift)
    db.commit()
    db.expire_all()
    return _get_person(db, current_user.id, person_id)


@router.put("/events/{event_id}/message", response_model=PersonOut)
def save_message(
    event_id: int, data: MessageInput, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Prepares the message for the next occurrence of a date."""
    event = _get_event(db, current_user.id, event_id)
    event.message = data.message
    event.message_date = _today() if data.message else None
    db.commit()
    return _get_person(db, current_user.id, event.person_id)
