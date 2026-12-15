#include <stdint.h>
#include <stdlib.h>

int64_t evaluate(const int64_t *sol, const int64_t **mj_table,
                 int64_t num_machines, int64_t num_jobs)
{
    int64_t *finish = calloc(num_machines, sizeof(*finish));
    if (!finish)
        return -1;

    for (int64_t i = 0; i < num_jobs; i++) {
        int64_t previous = 0;
        for (int64_t m = 0; m < num_machines; m++) {
            int64_t start = previous > finish[m] ? previous : finish[m];
            finish[m] = previous = start + mj_table[m][sol[i]];
        }
    }

    int64_t makespan = finish[num_machines - 1];
    free(finish);
    return makespan;
}
