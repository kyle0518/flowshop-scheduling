import numpy as np

from utils import Solution


class SimulatedAnnealing:
    def __init__(self, temperature, epoch_len, alpha, stopcriterion):
        if not (np.isfinite(temperature) and temperature > 0
                and np.isfinite(stopcriterion) and stopcriterion > 0):
            raise ValueError("temperature and stopcriterion must be finite and positive")
        if not 0 < alpha < 1:
            raise ValueError("alpha must be strictly between 0 and 1")
        if not isinstance(epoch_len, (int, np.integer)) or epoch_len < 1:
            raise ValueError("epoch_len must be a positive integer")
        self.temperature = temperature
        self.epoch_len = epoch_len
        self.alpha = alpha
        self.stopcriterion = stopcriterion

    def search(self, problem, init_sol=None, verbose=False):
        current = Solution(length=problem.sol_length, init_sol=init_sol)
        current.makespan = problem.evaluate(current)
        best = current
        temperature = self.temperature
        length = self.epoch_len
        epochs = 0
        record = {
            "per_update": [],
            "per_ffe": [current.makespan],
            "temperature": [],
        }

        while problem.sol_length >= 2 and temperature > self.stopcriterion:
            record["temperature"].append(temperature)
            if verbose:
                print(f"[Epoch {epochs + 1}] Temperature: {temperature}")

            for _ in range(length):
                a, b = np.random.choice(problem.sol_length, 2, replace=False)
                candidate = current.swap_neighborhood(a, b)
                candidate.makespan = problem.evaluate(candidate)
                delta = candidate.makespan - current.makespan
                if delta <= 0 or np.random.rand() < np.exp(-delta / temperature):
                    # Keep the best permutation even if a later uphill move is accepted.
                    current = candidate
                    record["per_update"].append(current.makespan)
                    if current.makespan < best.makespan:
                        best = current
                record["per_ffe"].append(current.makespan)
                if verbose:
                    print(f"Current: {current.makespan}; best: {best.makespan}")

            epochs += 1
            temperature = self.calculate_control(temperature)
            length = self.calculate_length(length)

        return best, epochs, len(record["per_ffe"]), record

    def calculate_control(self, temperature):
        return temperature * self.alpha

    def calculate_length(self, length):
        return length
