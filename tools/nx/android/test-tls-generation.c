#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef pthread_mutex_t Mutex;
#define mutexLock(m) do { assert(pthread_mutex_lock(m) == 0); } while (0)
#define mutexUnlock(m) do { assert(pthread_mutex_unlock(m) == 0); } while (0)
#define debugPrintf(...) ((void)0)
#include "tls-key-generation.inc"

static pthread_barrier_t barrier;
static unsigned shared_key;
static int marker;
static int dtor_calls;

static void sync_threads(void) {
    int rc = pthread_barrier_wait(&barrier);
    assert(rc == 0 || rc == PTHREAD_BARRIER_SERIAL_THREAD);
}

static void forbidden_destructor(void *value) {
    (void)value;
    abort();
}

static void *recycle_worker(void *unused) {
    (void)unused;
    assert(pthread_setspecific_fake(shared_key, &marker) == 0);
    sync_threads();
    sync_threads();
    assert(pthread_getspecific_fake(shared_key) == NULL);
    assert(pthread_setspecific_fake(shared_key, &marker) == 0);
    assert(pthread_getspecific_fake(shared_key) == &marker);
    sync_threads();
    return NULL;
}

static unsigned repeating_key;
static void repeating_destructor(void *value) {
    assert(value == &marker);
    assert(pthread_getspecific_fake(repeating_key) == NULL);
    ++dtor_calls;
    assert(pthread_setspecific_fake(repeating_key, value) == 0);
}
static void *repeat_worker(void *unused) {
    (void)unused;
    assert(pthread_setspecific_fake(repeating_key, &marker) == 0);
    return NULL;
}

int main(void) {
    pthread_t thread;
    assert(pthread_key_create_fake(&shared_key, forbidden_destructor) == 0);
    assert(pthread_setspecific_fake(shared_key, &marker) == 0);
    assert(pthread_barrier_init(&barrier, NULL, 2) == 0);
    assert(pthread_create(&thread, NULL, recycle_worker, NULL) == 0);
    sync_threads();
    unsigned old_key = shared_key;
    assert(pthread_key_delete_fake(shared_key) == 0);
    assert(pthread_key_delete_fake(shared_key) == EINVAL);
    assert(pthread_setspecific_fake(shared_key, &marker) == EINVAL);
    assert(pthread_getspecific_fake(shared_key) == NULL);
    assert(pthread_key_create_fake(&shared_key, NULL) == 0);
    assert(shared_key == old_key);
    assert(pthread_getspecific_fake(shared_key) == NULL);
    sync_threads();
    sync_threads();
    assert(pthread_join(thread, NULL) == 0);
    assert(pthread_barrier_destroy(&barrier) == 0);
    assert(pthread_key_delete_fake(shared_key) == 0);

    assert(pthread_key_create_fake(&repeating_key, repeating_destructor) == 0);
    assert(pthread_create(&thread, NULL, repeat_worker, NULL) == 0);
    assert(pthread_join(thread, NULL) == 0);
    assert(dtor_calls == 4);
    assert(pthread_key_delete_fake(repeating_key) == 0);

    unsigned keys[FAKE_KEYS_MAX], extra;
    for (unsigned i = 0; i < FAKE_KEYS_MAX; ++i)
        assert(pthread_key_create_fake(&keys[i], NULL) == 0);
    assert(pthread_key_create_fake(&extra, NULL) == EAGAIN);
    for (unsigned i = 0; i < FAKE_KEYS_MAX; ++i)
        assert(pthread_key_delete_fake(keys[i]) == 0);

    /* Main-thread storage is otherwise reclaimed at process shutdown. */
    KeyValues *kv = pthread_getspecific(master_key);
    assert(kv != NULL);
    master_key_dtor(kv);
    assert(pthread_key_delete(master_key) == 0);
    puts("TLS key generation and destructor tests PASS");
}
