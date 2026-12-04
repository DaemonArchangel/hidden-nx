/* Candidate-only replacement for the pinned wrapper TLS key table.
 * Preserve the 128-key, 1-based public key contract.  Generation tags prevent
 * a newly allocated key from exposing values stored by its previous owner.
 * One real pthread key per process, with per-thread slots as before.
 */
#define FAKE_KEYS_MAX 128

static Mutex key_mutex;
static struct {
  int used;
  uint64_t generation;
  void (*dtor)(void *);
} key_table[FAKE_KEYS_MAX];
static pthread_key_t master_key;
static int master_key_ready;

typedef struct {
  void *value;
  uint64_t generation;
} KeySlot;

typedef struct {
  KeySlot slots[FAKE_KEYS_MAX];
} KeyValues;

static void master_key_dtor(void *p) {
  KeyValues *kv = p;
  /* pthread clears the master key before invoking this destructor. Restore
   * it so callbacks using the fake TLS API operate on the same slots. */
  if (pthread_setspecific(master_key, kv) != 0)
    abort();
  for (int iter = 0; iter < 4; ++iter) {
    int again = 0;
    for (unsigned i = 0; i < FAKE_KEYS_MAX; ++i) {
      void (*dtor)(void *) = NULL;
      void *value = NULL;
      mutexLock(&key_mutex);
      KeySlot *slot = &kv->slots[i];
      if (key_table[i].used && slot->generation == key_table[i].generation &&
          key_table[i].dtor && slot->value) {
        dtor = key_table[i].dtor;
        value = slot->value;
        slot->value = NULL;
      }
      mutexUnlock(&key_mutex);
      /* Never invoke user code while holding the table lock. */
      if (dtor) {
        dtor(value);
        again = 1;
      }
    }
    if (!again)
      break;
  }
  if (pthread_setspecific(master_key, NULL) != 0)
    abort();
  free(kv);
}

int pthread_key_create_fake(unsigned *key, void (*dtor)(void *)) {
  if (!key)
    return EINVAL;
  mutexLock(&key_mutex);
  if (!master_key_ready) {
    if (pthread_key_create(&master_key, master_key_dtor) != 0) {
      mutexUnlock(&key_mutex);
      debugPrintf("pthread_key_create_fake: master key allocation failed\n");
      return EAGAIN;
    }
    master_key_ready = 1;
  }
  for (unsigned i = 0; i < FAKE_KEYS_MAX; ++i) {
    /* Retire a slot instead of allowing its generation to wrap. */
    if (!key_table[i].used && key_table[i].generation != UINT64_MAX) {
      ++key_table[i].generation;
      key_table[i].used = 1;
      key_table[i].dtor = dtor;
      *key = i + 1;
      mutexUnlock(&key_mutex);
      return 0;
    }
  }
  mutexUnlock(&key_mutex);
  return EAGAIN;
}

int pthread_key_delete_fake(unsigned key) {
  if (key == 0 || key > FAKE_KEYS_MAX)
    return EINVAL;
  mutexLock(&key_mutex);
  if (!key_table[key - 1].used) {
    mutexUnlock(&key_mutex);
    return EINVAL;
  }
  key_table[key - 1].used = 0;
  key_table[key - 1].dtor = NULL;
  mutexUnlock(&key_mutex);
  return 0;
}

void *pthread_getspecific_fake(unsigned key) {
  if (key == 0 || key > FAKE_KEYS_MAX)
    return NULL;
  void *value = NULL;
  mutexLock(&key_mutex);
  if (master_key_ready && key_table[key - 1].used) {
    KeyValues *kv = pthread_getspecific(master_key);
    if (kv && kv->slots[key - 1].generation == key_table[key - 1].generation)
      value = kv->slots[key - 1].value;
  }
  mutexUnlock(&key_mutex);
  return value;
}

int pthread_setspecific_fake(unsigned key, const void *value) {
  if (key == 0 || key > FAKE_KEYS_MAX)
    return EINVAL;
  mutexLock(&key_mutex);
  if (!master_key_ready || !key_table[key - 1].used) {
    mutexUnlock(&key_mutex);
    return EINVAL;
  }
  KeyValues *kv = pthread_getspecific(master_key);
  if (!kv) {
    if (!value) {
      mutexUnlock(&key_mutex);
      return 0;
    }
    kv = calloc(1, sizeof(*kv));
    if (!kv) {
      mutexUnlock(&key_mutex);
      return ENOMEM;
    }
    int result = pthread_setspecific(master_key, kv);
    if (result != 0) {
      free(kv);
      mutexUnlock(&key_mutex);
      return result;
    }
  }
  kv->slots[key - 1].generation = key_table[key - 1].generation;
  kv->slots[key - 1].value = (void *)value;
  mutexUnlock(&key_mutex);
  return 0;
}
