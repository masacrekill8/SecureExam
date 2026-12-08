from math import ceil
from threading import Lock
from time import monotonic

from flask import current_app, jsonify, request, session

from app.login_security import consume_quota


# Las categorías tienen cupos independientes. El límite temprano se aplica por worker.
ENDPOINT_CLASSES = {
    'auth.login': 'login',
    'groups.list_students': 'report',
    'admin.list_users': 'report',
    'exams.progress': 'report',
    'exams.progress_csv': 'report',
    'dashboard.profesor_submissions': 'report',
    'exams.start': 'start',
    'exams.save_answer': 'save',
    'exams.remaining_time': 'save',
    'exams.submit': 'submit',
    'exams.cancel_attempt': 'submit',
}
WORKER_LIMITS = {
    # Solicitudes por segundo y ráfaga inicial.
    'login': (3, 8),
    'report': (8, 16),
    'public': (40, 80),
    'session': (40, 80),
    'start': (25, 50),
    'save': (100, 150),
    'submit': (30, 60),
}
USER_LIMITS = {
    # Solicitudes por cuenta y ventana compartida en PostgreSQL.
    'report': (20, 60),
    'start': (20, 60),
    'save': (240, 60),
    'submit': (20, 60),
}


def rate_limited(retry_after):
    return (
        jsonify(error='Hay demasiadas solicitudes. Vuelve a intentar en unos segundos.', code='rate_limited'),
        429,
        {'Retry-After': str(retry_after)},
    )


def install_traffic_guard(app):
    state = {}
    notices = {}
    lock = Lock()

    @app.before_request
    def limit_worker_traffic():
        if request.endpoint in {'static', 'health'}:
            return None
        route_class = ENDPOINT_CLASSES.get(request.endpoint)
        if route_class != 'login':
            route_class = (route_class or 'session') if session.get('auth_token') else 'public'
        limits = current_app.config.get('WORKER_TRAFFIC_LIMITS', WORKER_LIMITS)
        rate, burst = limits[route_class]
        with lock:
            now = monotonic()
            tokens, last = state.get(route_class, (burst, now))
            tokens = min(burst, tokens + (now - last) * rate)
            if tokens >= 1:
                state[route_class] = tokens - 1, now
                return None
            state[route_class] = tokens, now
            should_log = now >= notices.get(route_class, float('-inf')) + 60
            if should_log:
                notices[route_class] = now
        if should_log:
            app.logger.warning('traffic.worker_rate_limited category=%s', route_class)
        return rate_limited(max(1, ceil((1 - tokens) / rate)))


def limit_authenticated_traffic(user_id):
    route_class = ENDPOINT_CLASSES.get(request.endpoint)
    if route_class not in USER_LIMITS:
        return None
    limits = current_app.config.get('USER_TRAFFIC_LIMITS', USER_LIMITS)
    maximum, seconds = limits[route_class]
    retry = consume_quota(((f'account:{route_class}:{user_id}', maximum),), seconds)
    return rate_limited(retry) if retry is not None else None
