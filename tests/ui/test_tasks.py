from learning_marathon.ui.tasks import AiTasks


def test_a_marathons_own_step_does_not_wait_for_itself() -> None:
    tasks = AiTasks()
    tasks.start(1, "Module 2")
    assert not tasks.busy_for_another(1)
    assert tasks.busy_for_another(2)


def test_every_step_waits_for_a_lookup_in_settings() -> None:
    tasks = AiTasks()
    tasks.start(1, "Domestika", in_settings=True)
    assert tasks.wait_note().startswith("Settings is still looking up “Domestika”.")
    assert tasks.busy_for_another(1)  # even the marathon whose Settings started it
    assert tasks.busy_for_another(2)
    tasks.finish(1)
    assert not tasks.busy and not tasks.busy_for_another(1)
