from aiogram.fsm.state import State, StatesGroup


class AuthStates(StatesGroup):
    wait_for_id = State()
