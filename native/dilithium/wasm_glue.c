/* Browser entry points around the unmodified pq-crystals reference code (Dilithium3 / ML-DSA-65).
   JavaScript writes inputs into these buffers, calls a function, and reads the result back. */
#include <stddef.h>
#include <stdint.h>

#include "api.h"
#include "randombytes.h"

#define MSG_MAX 16384
#define EXPORT(name) __attribute__((export_name(name)))

static uint8_t pk[pqcrystals_dilithium3_PUBLICKEYBYTES];
static uint8_t sk[pqcrystals_dilithium3_SECRETKEYBYTES];
static uint8_t sig[pqcrystals_dilithium3_BYTES];
static uint8_t msg[MSG_MAX];
static uint8_t ctx[255];

/* filled by crypto.getRandomValues on the JavaScript side */
__attribute__((import_module("env"), import_name("random"))) void js_random(uint8_t *out, size_t len);
void randombytes(uint8_t *out, size_t len) { js_random(out, len); }

/* freestanding build: no libc */
void *memcpy(void *d, const void *s, size_t n) {
  for (size_t i = 0; i < n; i++) ((uint8_t *)d)[i] = ((const uint8_t *)s)[i];
  return d;
}
void *memset(void *d, int c, size_t n) {
  for (size_t i = 0; i < n; i++) ((uint8_t *)d)[i] = (uint8_t)c;
  return d;
}

EXPORT("pk_ptr") uint8_t *pk_ptr(void) { return pk; }
EXPORT("sk_ptr") uint8_t *sk_ptr(void) { return sk; }
EXPORT("sig_ptr") uint8_t *sig_ptr(void) { return sig; }
EXPORT("msg_ptr") uint8_t *msg_ptr(void) { return msg; }
EXPORT("ctx_ptr") uint8_t *ctx_ptr(void) { return ctx; }

EXPORT("keypair") int keypair(void) { return pqcrystals_dilithium3_ref_keypair(pk, sk); }

/* returns the signature length, or -1 */
EXPORT("sign") int sign(size_t mlen, size_t ctxlen) {
  size_t len = 0;
  if (mlen > MSG_MAX || ctxlen > sizeof ctx) return -1;
  if (pqcrystals_dilithium3_ref_signature(sig, &len, msg, mlen, ctx, ctxlen, sk)) return -1;
  return (int)len;
}

/* returns 1 only for a valid signature */
EXPORT("verify") int verify(size_t siglen, size_t mlen, size_t ctxlen) {
  if (mlen > MSG_MAX || ctxlen > sizeof ctx || siglen != sizeof sig) return 0;
  return pqcrystals_dilithium3_ref_verify(sig, siglen, msg, mlen, ctx, ctxlen, pk) == 0;
}

/* clear the secret key once signing is done */
EXPORT("wipe") void wipe(void) { memset(sk, 0, sizeof sk); }
