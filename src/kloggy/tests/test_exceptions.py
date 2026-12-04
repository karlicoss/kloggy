"""
X: exceptions.
"""

from collections.abc import Callable

from .common import check_logs, check_logs_same_as_stdlib, run


def raised() -> ValueError:
    """
    An exception which has a traceback, since it was raised.
    """

    def fail() -> None:
        raise ValueError('boom')

    try:
        fail()
    except ValueError as e:
        return e
    raise AssertionError('unreachable')


def never_raised() -> KeyError:
    """
    An exception which has no traceback, since it was never raised, e.g. one yielded as a value.
    """
    error = KeyError('id')
    error.add_note('^ while processing photo.jpg')  # as in HPI: '^' points at the exception line above
    return error


def test_x1_error() -> None:
    """
    An exception logged as the message at ERROR shows its traceback, even outside an except block.
    """

    def test(*, raised: Callable[[], ValueError]) -> None:
        from kloggy import get_logger

        error = raised()
        get_logger('pkg.mod').error(error)

    lines = run(test, raised=raised)
    assert lines[:2] == ['KLOGGY ERROR pkg.mod: boom', 'Traceback (most recent call last):'], lines
    assert lines[-1] == 'ValueError: boom', lines


def test_x1_exception_outside_handler() -> None:
    """
    Same for logger.exception() outside an except block, which stdlib would print with 'NoneType: None' instead.
    """

    def test(*, raised: Callable[[], ValueError]) -> None:
        from kloggy import get_logger

        error = raised()
        get_logger('pkg.mod').exception(error)  # deliberately outside an except block

    lines = run(test, raised=raised)
    assert lines[:2] == ['KLOGGY ERROR pkg.mod: boom', 'Traceback (most recent call last):'], lines
    assert lines[-1] == 'ValueError: boom', lines


def test_x1_never_raised() -> None:
    """
    An exception that was never raised has no traceback, but its type and notes are still shown, as with exc_info=e.
    Also for logger.exception() outside an except block, rather than stdlib's 'NoneType: None', and at CRITICAL.
    """

    def test(*, never_raised: Callable[[], KeyError]) -> None:
        from kloggy import get_logger

        logger = get_logger('pkg.mod')
        logger.error(never_raised())
        logger.exception(never_raised())  # noqa: LOG004 - deliberately outside an except block
        logger.critical(never_raised())

    lines = run(test, never_raised=never_raised)
    assert lines == [
        "KLOGGY ERROR pkg.mod: 'id'",
        "KeyError: 'id'",
        '^ while processing photo.jpg',
        "KLOGGY ERROR pkg.mod: 'id'",
        "KeyError: 'id'",
        '^ while processing photo.jpg',
        "KLOGGY CRITICAL pkg.mod: 'id'",
        "KeyError: 'id'",
        '^ while processing photo.jpg',
    ], lines


def test_x1_never_raised_cause() -> None:
    """
    Its cause chain is shown too, with the cause's traceback if the cause was raised,
      e.g. for an error yielded with more context, with the original error as its cause.
    """

    def test(*, raised: Callable[[], ValueError]) -> None:
        from kloggy import get_logger

        error = RuntimeError('while parsing b.json')
        error.__cause__ = raised()
        get_logger('pkg.mod').error(error)

    lines = run(test, raised=raised)
    # the traceback is the cause's: stdlib prints the chain starting from the cause
    assert lines[:2] == ['KLOGGY ERROR pkg.mod: while parsing b.json', 'Traceback (most recent call last):'], lines
    assert lines[-5:] == [
        'ValueError: boom',
        '',
        'The above exception was the direct cause of the following exception:',
        '',
        'RuntimeError: while parsing b.json',
    ], lines


def test_x1_warning() -> None:
    """
    Below ERROR, it's just the message: e.g. warnings are often expected failures, like a file that's skipped.
    """

    def test(*, raised: Callable[[], ValueError], never_raised: Callable[[], KeyError]) -> None:
        from kloggy import get_logger

        logger = get_logger('pkg.mod')
        logger.warning(raised())  # LOGS: KLOGGY WARNING pkg.mod: boom
        logger.warning(never_raised())  # LOGS: KLOGGY WARNING pkg.mod: 'id'

    check_logs(test, raised=raised, never_raised=never_raised)


def test_x1_explicit_exc_info() -> None:
    """
    An explicit exc_info always wins, also exc_info=False asking for no traceback.
    """

    def test(*, raised: Callable[[], ValueError], never_raised: Callable[[], KeyError]) -> None:
        from kloggy import get_logger

        error = raised()
        logger = get_logger('pkg.mod')
        logger.error(error, exc_info=False)
        logger.error(error, exc_info=KeyError('other'))
        logger.error(never_raised(), exc_info=False)
        logger.error(never_raised(), exc_info=ValueError('other'))

    lines = run(test, raised=raised, never_raised=never_raised)
    assert lines == [
        'KLOGGY ERROR pkg.mod: boom',
        'KLOGGY ERROR pkg.mod: boom',
        "KeyError: 'other'",
        "KLOGGY ERROR pkg.mod: 'id'",
        "KLOGGY ERROR pkg.mod: 'id'",
        'ValueError: other',
    ], lines


def test_x1_app_configured() -> None:
    """
    Only kloggy's own output shows the traceback: once the app configures logging, its handlers get the usual stdlib behaviour.
    So library code should still pass exc_info=e.
    """

    def test(*, raised: Callable[[], ValueError], use_kloggy: bool) -> None:
        import logging

        from kloggy import get_logger

        error = raised()
        logging.basicConfig(format='APP %(levelname)s %(name)s: %(message)s')
        (get_logger if use_kloggy else logging.getLogger)('pkg.mod').error(error)  # LOGS: APP ERROR pkg.mod: boom

    check_logs_same_as_stdlib(test, raised=raised)
