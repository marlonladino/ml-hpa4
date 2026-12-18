/* ML-HPA4 scripted router: grid A* engine (compiled by scripts/route_lib.py, called through ctypes).
 *
 * Grid: nl layers x ny rows x nx columns. State = (layer, y, x, dir) with dir 0..7 = arrival direction
 * (8 = start, no direction). Moves: 8 neighbours on the same layer (no 135/180 degree turns), and a via
 * (layer change at the same cell) where viaok[y*nx+x] != 0.
 *   step cost = length (1 or sqrt2) * (layer_mult[l] + cost[l][y][x])
 *   turn cost = turn45 per 45 degrees of direction change; via cost = via_cost
 * cost < 0 marks a blocked cell. src / dst are masks over (l, y, x). Heuristic = octile distance to the
 * bounding box of dst (admissible with min layer_mult). Returns the path length (cells), or -1 if none,
 * path written to out as (x, y, l) triples from source to destination.
 */
#include <stdlib.h>
#include <math.h>
#include <string.h>

typedef struct { float f; int s; } HE;
static HE *heap; static long hn, hcap;
static void hpush(float f, int s) {
    if (hn >= hcap) { hcap = hcap ? hcap * 2 : 1 << 16; heap = realloc(heap, hcap * sizeof(HE)); }
    long i = hn++;
    while (i > 0) { long p = (i - 1) / 2; if (heap[p].f <= f) break; heap[i] = heap[p]; i = p; }
    heap[i].f = f; heap[i].s = s;
}
static HE hpop(void) {
    HE top = heap[0], last = heap[--hn];
    long i = 0;
    for (;;) { long c = 2 * i + 1; if (c >= hn) break; if (c + 1 < hn && heap[c + 1].f < heap[c].f) c++;
        if (heap[c].f >= last.f) break; heap[i] = heap[c]; i = c; }
    heap[i] = last; return top;
}

static const int DX[8] = {1, 1, 0, -1, -1, -1, 0, 1};
static const int DY[8] = {0, 1, 1, 1, 0, -1, -1, -1};

int astar(int nx, int ny, int nl, const float *cost, const unsigned char *viaok,
          const unsigned char *src, const unsigned char *dst,
          float via_cost, float turn45, const float *layer_mult, int *out, int maxlen)
{
    long ncell = (long)nx * ny * nl, nst = ncell * 9;
    float *g = malloc(nst * sizeof(float));
    int *par = malloc(nst * sizeof(int));
    unsigned char *closed = calloc(nst, 1);
    if (!g || !par || !closed) return -2;
    for (long i = 0; i < nst; i++) g[i] = 1e30f;
    int bx0 = nx, by0 = ny, bx1 = -1, by1 = -1;
    for (long c = 0; c < ncell; c++) if (dst[c]) {
        int x = c % nx, y = (c / nx) % ny;
        if (x < bx0) bx0 = x; if (x > bx1) bx1 = x; if (y < by0) by0 = y; if (y > by1) by1 = y; }
    if (bx1 < 0) { free(g); free(par); free(closed); return -3; }
    float mm = layer_mult[0]; for (int l = 1; l < nl; l++) if (layer_mult[l] < mm) mm = layer_mult[l];
    hn = 0;
#define H(x, y) ({ int ddx = (x) < bx0 ? bx0 - (x) : ((x) > bx1 ? (x) - bx1 : 0); \
                   int ddy = (y) < by0 ? by0 - (y) : ((y) > by1 ? (y) - by1 : 0); \
                   int mn = ddx < ddy ? ddx : ddy, mx = ddx < ddy ? ddy : ddx; \
                   mm * (float)(mx - mn + 1.41421356f * mn); })
    for (long c = 0; c < ncell; c++) if (src[c] && cost[c] >= 0) {
        int x = c % nx, y = (c / nx) % ny;
        long s = c * 9 + 8; g[s] = 0; par[s] = -1; hpush(H(x, y), (int)s);
    }
    long goal = -1;
    while (hn > 0) {
        HE e = hpop(); long s = e.s;
        if (closed[s]) continue;
        closed[s] = 1;
        long c = s / 9; int d = s % 9;
        int x = c % nx, y = (c / nx) % ny, l = c / ((long)nx * ny);
        if (dst[c]) { goal = s; break; }
        float gs = g[s];
        for (int k = 0; k < 8; k++) {
            int t = 0;
            if (d < 8) { int dd = abs(k - d); if (dd > 4) dd = 8 - dd; if (dd > 2) continue; t = dd; }
            int x2 = x + DX[k], y2 = y + DY[k];
            if (x2 < 0 || y2 < 0 || x2 >= nx || y2 >= ny) continue;
            long c2 = ((long)l * ny + y2) * nx + x2;
            if (cost[c2] < 0) continue;
            if (k & 1) { /* diagonal: do not cut corners between two blocked cells */
                long ca = ((long)l * ny + y) * nx + x2, cb = ((long)l * ny + y2) * nx + x;
                if (cost[ca] < 0 && cost[cb] < 0) continue; }
            float len = (k & 1) ? 1.41421356f : 1.0f;
            float ng = gs + len * (layer_mult[l] + cost[c2]) + t * turn45;
            long s2 = c2 * 9 + k;
            if (ng < g[s2]) { g[s2] = ng; par[s2] = (int)s; hpush(ng + H(x2, y2), (int)s2); }
        }
        if (viaok[(long)y * nx + x]) for (int l2 = 0; l2 < nl; l2++) if (l2 != l) {
            long c2 = ((long)l2 * ny + y) * nx + x;
            if (cost[c2] < 0) continue;
            float ng = gs + via_cost;
            long s2 = c2 * 9 + 8;
            if (ng < g[s2]) { g[s2] = ng; par[s2] = (int)s; hpush(ng + H(x, y), (int)s2); }
        }
    }
    int n = -1;
    if (goal >= 0) {
        n = 0;
        for (long s = goal; s >= 0; s = par[s]) n++;
        if (n > maxlen) n = -4;
        else { int i = n; for (long s = goal; s >= 0; s = par[s]) { long c = s / 9; i--;
                out[3 * i] = c % nx; out[3 * i + 1] = (c / nx) % ny; out[3 * i + 2] = c / ((long)nx * ny); } }
    }
    free(g); free(par); free(closed);
    return n;
}
