"""Run-local admission and hard limits. Reservations never authorize extra calls."""
import time


class RequestLimitExceeded(RuntimeError):
    def __init__(self, message, *, reason='call_budget'):
        super().__init__(message)
        self.reason = reason


class RunBudget:
    def __init__(self, maximum=None, reserve=3):
        if maximum is not None and (type(maximum) is not int or maximum < 1):
            raise ValueError('max_calls must be a positive integer or null')
        if type(reserve) is not int or reserve < 0:
            raise ValueError('closure_reserve_calls must be a nonnegative integer')
        self.maximum, self.reserve, self.used = maximum, reserve, 0
        self.phase = 'unmanaged'
        self.deadline = None
        self.time_reserve = 0
        self.denied_reason = ''
        self.external_probe = None
        self.attempt_seconds = []

    def record_duration(self, seconds):
        self.attempt_seconds = [*self.attempt_seconds[-9:], max(0, seconds)]

    @property
    def estimated_call_seconds(self):
        return max(self.attempt_seconds[-5:], default=0)

    def remaining(self):
        limits = [] if self.maximum is None else [max(0, self.maximum - self.used)]
        if self.external_probe:
            value = self.external_probe()
            if value is not None:
                limits.append(max(0, value))
        return min(limits) if limits else None

    def admission(self, calls=1, seconds=0):
        remaining = self.remaining()
        if self.denied_reason == 'call_budget' or remaining == 0:
            return 'call_budget'
        if self.deadline is not None:
            left = self.deadline - time.monotonic()
            if left <= 0:
                return 'time_budget'
            if left < self.time_reserve + seconds:
                return 'time_budget_closing'
        if remaining is not None and remaining < self.reserve + calls:
            return 'call_budget_closing'
        return ''

    def check(self):
        remaining = self.remaining()
        reason = ''
        if self.deadline is not None and time.monotonic() >= self.deadline:
            reason = 'time_budget'
        elif self.denied_reason == 'call_budget' or remaining == 0:
            reason = 'call_budget'
        elif self.phase == 'exploring':
            reason = self.admission()
        if reason:
            self.denied_reason = reason
            raise RequestLimitExceeded('调用/时间预算限制: ' + reason, reason=reason)

    def snapshot(self):
        return dict(max_calls=self.maximum, attempted_calls=self.used,
                    remaining_calls=self.remaining(), closure_reserve_calls=self.reserve,
                    closure_reserve_seconds=self.time_reserve, phase=self.phase,
                    estimated_call_seconds=self.estimated_call_seconds,
                    remaining_seconds=max(0, self.deadline-time.monotonic()) if self.deadline else None,
                    denied_reason=self.denied_reason)
