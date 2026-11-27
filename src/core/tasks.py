"""Background task execution and retry handlers with exponential backoff."""

from __future__ import annotations

import asyncio
import functools
import inspect
import logging
import random
import time
from collections.abc import Callable, Coroutine
from typing import Any, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


class MaxRetriesExceededError(RuntimeError):
    """Raised when a background task fails after exhausting all retry attempts."""

    def __init__(
        self, message: str, last_exception: BaseException | None = None
    ) -> None:
        super().__init__(message)
        self.last_exception = last_exception


class ExponentialBackoffRetry:
    """Configurable exponential backoff retry handler for background jobs."""

    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        backoff_factor: float = 2.0,
        retryable_exceptions: tuple[type[BaseException], ...] = (Exception,),
        jitter: bool = False,
    ) -> None:
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.backoff_factor = backoff_factor
        self.retryable_exceptions = retryable_exceptions
        self.jitter = jitter

    def compute_delay(self, attempt: int) -> float:
        """Compute exponential delay for given retry attempt."""
        delay = min(self.base_delay * (self.backoff_factor**attempt), self.max_delay)
        if self.jitter:
            delay += random.uniform(0.0, delay * 0.5)
        return min(delay, self.max_delay)

    async def execute_async(
        self,
        fn: Callable[..., Coroutine[Any, Any, T]],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        """Execute an asynchronous coroutine function with exponential backoff retries."""
        last_exc: BaseException | None = None
        for attempt in range(self.max_retries + 1):
            try:
                return await fn(*args, **kwargs)
            except self.retryable_exceptions as exc:
                last_exc = exc
                if attempt == self.max_retries:
                    break
                delay = self.compute_delay(attempt)
                logger.warning(
                    "Task execution failed on attempt %d/%d: %s. Retrying in %.2fs",
                    attempt + 1,
                    self.max_retries,
                    exc,
                    delay,
                )
                await asyncio.sleep(delay)

        raise MaxRetriesExceededError(
            f"Background task failed after {self.max_retries} retries: {last_exc}",
            last_exception=last_exc,
        ) from last_exc

    def execute_sync(
        self,
        fn: Callable[..., T],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        """Execute a synchronous function with exponential backoff retries."""
        last_exc: BaseException | None = None
        for attempt in range(self.max_retries + 1):
            try:
                return fn(*args, **kwargs)
            except self.retryable_exceptions as exc:
                last_exc = exc
                if attempt == self.max_retries:
                    break
                delay = self.compute_delay(attempt)
                logger.warning(
                    "Task execution failed on attempt %d/%d: %s. Retrying in %.2fs",
                    attempt + 1,
                    self.max_retries,
                    exc,
                    delay,
                )
                time.sleep(delay)

        raise MaxRetriesExceededError(
            f"Background task failed after {self.max_retries} retries: {last_exc}",
            last_exception=last_exc,
        ) from last_exc


def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    backoff_factor: float = 2.0,
    retryable_exceptions: tuple[type[BaseException], ...] = (Exception,),
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator to retry synchronous or asynchronous functions with exponential backoff."""
    handler = ExponentialBackoffRetry(
        max_retries=max_retries,
        base_delay=base_delay,
        max_delay=max_delay,
        backoff_factor=backoff_factor,
        retryable_exceptions=retryable_exceptions,
    )

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(fn):

            @functools.wraps(fn)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                return await handler.execute_async(fn, *args, **kwargs)

            return async_wrapper

        @functools.wraps(fn)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            return handler.execute_sync(fn, *args, **kwargs)

        return sync_wrapper

    return decorator


__all__ = [
    "ExponentialBackoffRetry",
    "MaxRetriesExceededError",
    "retry_with_backoff",
]
