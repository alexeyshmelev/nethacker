/* DEVELOPMENT DIAGNOSTIC ONLY.
 *
 * NetHack 3.6.7 still derives ubirthday from C time(), even when NLE fixes
 * moon/night effects. Preload this library to make that one function return
 * an explicitly declared epoch. No game state, RNG, clock_gettime(),
 * gettimeofday(), or monotonic timeout clock is intercepted.
 *
 * This changes the evaluation protocol. Results are not official scores.
 */
#include <errno.h>
#include <inttypes.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>

static void invalid_epoch(void)
{
    static const char message[] =
        "Nethacker time shim requires a valid NETHACKER_FROZEN_EPOCH\n";
    (void) write(STDERR_FILENO, message, sizeof(message) - 1);
    _exit(125);
}

__attribute__((visibility("default")))
time_t time(time_t *destination)
{
    const int saved_errno = errno;
    const char *input = getenv("NETHACKER_FROZEN_EPOCH");
    char *end = NULL;
    intmax_t parsed;
    time_t result;

    if (input == NULL || *input == '\0')
        invalid_epoch();
    errno = 0;
    parsed = strtoimax(input, &end, 10);
    if (errno != 0 || end == input || *end != '\0')
        invalid_epoch();
    result = (time_t) parsed;
    if ((intmax_t) result != parsed)
        invalid_epoch();
    if (destination != NULL)
        *destination = result;
    errno = saved_errno;
    return result;
}
