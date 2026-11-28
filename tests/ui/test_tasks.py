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


def test_a_lookup_in_global_settings_belongs_to_no_marathon() -> None:
    tasks = AiTasks()
    tasks.start(None, "Domestika", in_settings=True)
    assert tasks.busy and tasks.busy_for_another(None) and tasks.busy_for_another(1)
    tasks.finish(1)  # a marathon's finish can't clear it
    assert tasks.busy
    tasks.finish(None)
    assert not tasks.busy


def test_finishing_a_global_lookup_leaves_a_marathons_task_alone() -> None:
    tasks = AiTasks()
    tasks.start(1, "Module 2")
    tasks.finish(None)
    assert tasks.busy and tasks.marathon_id == 1
