from hashlib import sha256
from hmac import new as hmac_new
from time import time

from flask import current_app, request
from sqlalchemy import case, or_
from sqlalchemy.dialects.postgresql import insert

from app.extensions import db
from app.models.login_limit import LoginLimit


def consume_login_attempt(email):
    """Reserva un intento antes de comprobar la contraseña, incluso con varios workers."""
    seconds = 15 * 60
    now = int(time())
    window, elapsed = divmod(now, seconds)
    address = request.remote_addr or 'unknown'
    secret = current_app.secret_key.encode()

    with db.engine.begin() as connection:
        for scope, limit in ((f'ip:{address}', 60), (f'login:{address}:{email}', 8)):
            key = hmac_new(secret, scope.encode(), sha256).hexdigest()
            statement = insert(LoginLimit).values(key=key, window=window, count=1)
            statement = statement.on_conflict_do_update(
                index_elements=[LoginLimit.key],
                set_={
                    'window': window,
                    'count': case((LoginLimit.window < window, 1), else_=LoginLimit.count + 1),
                },
                where=or_(
                    LoginLimit.window < window,
                    (LoginLimit.window == window) & (LoginLimit.count < limit),
                ),
            ).returning(LoginLimit.key)
            if connection.execute(statement).scalar_one_or_none() is None:
                return seconds - elapsed

    return None
