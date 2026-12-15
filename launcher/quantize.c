// Host-side palette fitting for 80x112 NES covers. Input is the 64 RGB
// triples of the NES palette, four UI indices, then the RGB raster. Output
// is 16 palette indices, 35 attributes and the unpacked 2-bit raster.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { W = 80, H = 112, N = W*H, BLOCKS = N/256 };
typedef uint8_t RGB[3];
typedef uint8_t Palette[4];
typedef struct {
    Palette pal[4];
    uint8_t attr[BLOCKS];
} Plan;

static RGB nes[64], image[N];
static float error[64][N];

static int block(int i) {
    return (i/W/16)*5 + i%W/16;
}

// Give luminance edges (lettering, silhouettes) extra weight.
static float distance(float r, float g, float b) {
    float y = .30f*r + .55f*g + .15f*b;
    return .30f*y*y + .23f*r*r + .27f*g*g + .20f*b*b;
}

static float min2(float a, float b) { return a < b ? a : b; }

static float loss(int i, const Palette p) {
    return min2(min2(error[p[0]][i], error[p[1]][i]),
                min2(error[p[2]][i], error[p[3]][i]));
}

// Refine each free colour against the residual left by the other three.
// All quadrants using this palette contribute, including fine detail.
static void refine(Plan *plan, int slot) {
    int indices[N], n = 0;
    float residual[N];
    for (int i = 0; i < N; ++i)
        if (plan->attr[block(i)] == slot) indices[n++] = i;
    if (!n) return;
    uint8_t *p = plan->pal[slot];
    for (int k = 1; k < 4; ++k) {
        p[k] = 15;
        for (int j = 0; j < n; ++j) residual[j] = loss(indices[j], p);
        float best = 1e30f;
        for (int c = 0; c < 64; ++c) {
            if ((c & 15) >= 13 || c == 32) continue;
            float cost = 0;
            for (int j = 0; j < n; ++j)
                cost += min2(residual[j], error[c][indices[j]]);
            if (cost < best) {
                best = cost;
                p[k] = c;
            }
        }
    }
}

// Group 16x16 quadrants by their actual error. Start each extra palette
// on the quadrant least well served by the ones already available.
static float assign(Plan *plan, int slots, int *worst) {
    float costs[BLOCKS][4] = {{0}};
    for (int i = 0; i < N; ++i)
        for (int k = 0; k < slots; ++k)
            costs[block(i)][k] += loss(i, plan->pal[k]);
    float total = 0, highest = -1;
    for (int b = 0; b < BLOCKS; ++b) {
        int k = 0;
        for (int j = 1; j < slots; ++j)
            if (costs[b][j] < costs[b][k]) k = j;
        plan->attr[b] = k;
        total += costs[b][k];
        if (costs[b][k] > highest) {
            *worst = b;
            highest = costs[b][k];
        }
    }
    return total;
}

static Plan optimize(const Plan *initial) {
    Plan best = *initial;
    float score = 1e30f;
    int worst = 0;
    // Try both extremes: a global colour ramp and a detailed local seed.
    for (int global = 0; global <= 1; ++global) {
        Plan cur = *initial;
        for (int k = 1; k < 4; ++k) {
            assign(&cur, k, &worst);
            if (global && k == 1) memset(cur.attr, k, BLOCKS);
            else cur.attr[worst] = k;
            refine(&cur, k);
        }
        float previous = 1e30f;
        for (int pass = 0; pass < 7; ++pass) {
            float cost = assign(&cur, 4, &worst);
            if (cost < score) { score = cost; best = cur; }
            if (cost >= previous || pass == 6) break;
            previous = cost;
            for (int k = 1; k < 4; ++k) refine(&cur, k);
        }
    }
    return best;
}

// Restrained serpentine error diffusion. Limit the error exported by
// out-of-gamut pixels so flat coloured areas don't spill into lettering.
static void render(const Plan *plan, float amount, uint8_t pixels[N]) {
    float carry[2][W+2][3] = {{{0}}};
    for (int y = 0; y < H; ++y) {
        int d = (y & 1) ? -1 : 1;
        float (*row)[3] = carry[y&1], (*next)[3] = carry[1-(y&1)];
        memset(next, 0, sizeof(carry[0]));
        for (int x = d == 1 ? 1 : W; x >= 1 && x <= W; x += d) {
            int i = y*W + x-1;
            const uint8_t *p = plan->pal[plan->attr[block(i)]];
            float rgb[3], best = 1e30f;
            for (int c = 0; c < 3; ++c) rgb[c] = image[i][c] + row[x][c];
            for (int k = 0; k < 4; ++k) {
                const uint8_t *v = nes[p[k]];
                float dy = .30f*(rgb[0]-v[0]) + .55f*(rgb[1]-v[1]) + .15f*(rgb[2]-v[2]);
                float cost = distance(rgb[0]-v[0], rgb[1]-v[1], rgb[2]-v[2]) + 0.75f*dy*dy;
                if (cost < best) { best = cost; pixels[i] = k; }
            }
            for (int c = 0; c < 3; ++c) {
                float e = rgb[c] - nes[p[pixels[i]]][c];
                e = min2(80, -min2(80, -e)) * amount / 16;
                row[x+d][c] += e*7;
                next[x-d][c] += e*3;
                next[x][c] += e*5;
                next[x+d][c] += e;
            }
        }
    }
}

int main(int argc, char **argv) {
    Plan plan;
    uint8_t pixels[N];
    memset(&plan, 15, sizeof(plan));
    if (argc != 2 || fread(nes, 1, sizeof(nes), stdin) != sizeof(nes) ||
        fread(plan.pal[0], 1, 4, stdin) != 4 ||
        fread(image, 1, sizeof(image), stdin) != sizeof(image)) return 1;
    for (int k = 0; k < 4; ++k) if (plan.pal[0][k] >= 64) return 1;
    for (int c = 0; c < 64; ++c)
        for (int i = 0; i < N; ++i)
            error[c][i] = distance(image[i][0]-nes[c][0], image[i][1]-nes[c][1],
                                   image[i][2]-nes[c][2]);
    plan = optimize(&plan);
    render(&plan, strtof(argv[1], NULL), pixels);
    fwrite(plan.pal, 1, 16, stdout);
    fwrite(plan.attr, 1, BLOCKS, stdout);
    fwrite(pixels, 1, N, stdout);
    return ferror(stdout);
}
