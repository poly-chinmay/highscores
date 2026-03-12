import math

class AdaptiveEngine:
    """
    Pure mathematical core for the 1-PL Item Response Theory (Rasch) Model.
    This class is completely stateless and contains zero database or I/O operations.
    """

    def __init__(self, k_factor: float = 0.3):
        self.k_factor = k_factor

    def probability_correct(self, theta: float, b: float) -> float:
        """
        Computes the probability of a correct response under the 1-PL model.
        Formula: P(θ) = 1 / (1 + exp(-(θ - b)))
        """
        theta = max(0.0, min(1.0, theta))
        b = max(0.0, min(1.0, b))
        return 1.0 / (1.0 + math.exp(-(theta - b)))

    def update_theta(self, old_theta: float, difficulty: float, is_correct: bool) -> float:
        """
        Updates the student's ability estimate using a bounded gradient descent step.
        """
        response_val = 1.0 if is_correct else 0.0
        expected_prob = self.probability_correct(old_theta, difficulty)
        
        step = self.k_factor * (response_val - expected_prob)
        new_theta = old_theta + step
        
        return max(0.0, min(1.0, new_theta))
