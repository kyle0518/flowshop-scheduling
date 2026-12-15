import {problem, solve} from './solver.mjs';

self.onmessage = ({data}) => {
  try {
    self.postMessage({result: solve(problem(data.times), data.options)});
  } catch (error) {
    self.postMessage({error: error.message || 'Could not solve the schedule.'});
  }
};
