"""
services/watchlist_service.py — CineLog

Business logic for a user's watchlist (films they want to watch).
"""

from app import db
from models import Film, WatchlistEntry
from services.collection_service import FilmNotFoundError


def save_to_watchlist(user_id, film_id, public=True):
    """
    Add a film to a user's watchlist.

    Args:
        user_id (int): ID of the user.
        film_id (int): ID of the film.
        public (bool): Whether the watchlist entry is visible to other users.

    Returns:
        WatchlistEntry: The newly created entry.

    Raises:
        FilmNotFoundError: If film_id does not exist.
    """
    film = Film.query.get(film_id)
    if film is None:
        raise FilmNotFoundError(f"No film found with id '{film_id}'")

    entry = WatchlistEntry(user_id=user_id, film_id=film_id, public=public)
    db.session.add(entry)
    db.session.commit()
    return entry


def get_watchlist(user_id):
    """
    Return all films in a user's watchlist, sorted alphabetically by title.

    Args:
        user_id (int): ID of the user.

    Returns:
        list[dict]: List of film dicts with date_added and public attached.
    """
    entries = (
        WatchlistEntry.query
        .filter_by(user_id=user_id)
        .join(Film)
        .order_by(Film.title.asc())
        .all()
    )

    result = []
    for entry in entries:
        film_dict = entry.film.to_dict()
        film_dict["date_added"] = entry.date_added.isoformat()
        film_dict["public"] = entry.public
        result.append(film_dict)

    return result

# TODO: dedupe? ask reviewer
