from aiogram.fsm.state import State, StatesGroup


class PlaylistForm(StatesGroup):
    waiting_for_name = State()


class BroadcastForm(StatesGroup):
    waiting_for_message = State()


class TrimForm(StatesGroup):
    waiting_for_file = State()


class RecognizeForm(StatesGroup):
    waiting_for_file = State()


class PromoForm(StatesGroup):
    waiting_for_promo = State()
