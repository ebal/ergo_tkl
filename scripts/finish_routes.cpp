// Copyright 2026 Evaggelos Balaskas
// SPDX-License-Identifier: GPL-2.0-or-later
//
// Rip-up-and-reroute router for the connections Freerouting leaves open.
// finish_routes.py feeds it and puts the result back into the board.
//
//   finish_routes IN OUT [MAX_ROUTES]
//
// Grid maze router (A*, 0.05 mm, F.Cu / In2.Cu / B.Cu, 45 degree steps). Pads, holes,
// edges and locked copper are walls; tracks and vias of other nets may be crossed at a
// price. What a new path crosses is ripped up and routed again later; every crossing
// makes the place dearer, so the nets end up sharing the space. All distances of new
// copper are checked exactly (not on the grid) before it is kept.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <fstream>
#include <iostream>
#include <map>
#include <numeric>
#include <set>
#include <string>
#include <vector>
using namespace std;

static const double G = 0.05, CL = 0.15, EDGE_CL = 0.305, HOLE_CL = 0.25, VIA_R = 0.3, VIA_H = 0.15, EPS = 0.003;
static const int NL = 3, C_STEP = 10, C_DIAG = 14, C_VIA = 450;

struct P2 { double x, y; };
struct Pad { int net; bool round; P2 c; double hx, hy; int mask; double drill; };   // net -1: bare hole
struct Trk { int net, layer; P2 a, b; double hw; bool locked, alive; };
struct Via { int net; P2 c; bool locked, alive; };
struct Net { string name; double w; bool plane; };
struct Edge { P2 a, b; };

static vector<Pad> pads; static vector<Trk> trk; static vector<Via> via; static map<int, Net> nets;
static vector<Edge> edges; static vector<vector<P2>> outline;
static double X0, Y0; static int NX, NY;
static vector<float> hist;                       // price of contested cells
static double soft_price = 2;

static int bit_count(int m) { int c = 0; while (m) { m &= m - 1; c++; } return c; }   // portable popcount
static double dps(P2 p, P2 a, P2 b) {
    double dx = b.x - a.x, dy = b.y - a.y, L = dx * dx + dy * dy, t = L > 0 ? ((p.x - a.x) * dx + (p.y - a.y) * dy) / L : 0;
    t = max(0.0, min(1.0, t)); return hypot(p.x - a.x - t * dx, p.y - a.y - t * dy);
}
static double crs(P2 o, P2 a, P2 b) { return (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x); }
static double dss(P2 a, P2 b, P2 c, P2 d) {
    if (((crs(a, b, c) > 0) != (crs(a, b, d) > 0)) && ((crs(c, d, a) > 0) != (crs(c, d, b) > 0))) return 0;
    return min(min(dps(a, c, d), dps(b, c, d)), min(dps(c, a, b), dps(d, a, b)));
}
static double dpr(P2 p, const Pad &r) {          // point to pad copper (rectangles square to the board)
    if (r.round) return hypot(p.x - r.c.x, p.y - r.c.y) - r.hx;
    double dx = fabs(p.x - r.c.x) - r.hx, dy = fabs(p.y - r.c.y) - r.hy;
    return hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0);
}
static double dsr(P2 a, P2 b, const Pad &r) {    // segment to pad copper
    if (r.round) return dps(r.c, a, b) - r.hx;
    if (dpr(a, r) <= 0 || dpr(b, r) <= 0) return 0;
    P2 q[4] = {{r.c.x - r.hx, r.c.y - r.hy}, {r.c.x + r.hx, r.c.y - r.hy}, {r.c.x + r.hx, r.c.y + r.hy}, {r.c.x - r.hx, r.c.y + r.hy}};
    double d = 1e9; for (int i = 0; i < 4; i++) d = min(d, dss(a, b, q[i], q[(i + 1) & 3])); return d;
}
// exact check of new copper against everything fixed; collects the tracks and vias it hits
static bool seg_ok(int net, int l, P2 a, P2 b, double hw, vector<int> *ht, vector<int> *hv) {
    for (auto &e : edges) if (dss(a, b, e.a, e.b) < EDGE_CL + hw - 1e-6) return false;
    for (auto &p : pads) {
        if (p.net == net) continue;
        double need = (p.net < 0 ? HOLE_CL : CL) + hw - 1e-6;
        if ((p.net < 0 || p.mask >> l & 1) && dsr(a, b, p) < need) return false;
    }
    for (size_t i = 0; i < trk.size(); i++) { auto &t = trk[i];
        if (!t.alive || t.net == net || t.layer != l) continue;
        if (max(a.x, b.x) + 1 < min(t.a.x, t.b.x) || min(a.x, b.x) - 1 > max(t.a.x, t.b.x) || max(a.y, b.y) + 1 < min(t.a.y, t.b.y) || min(a.y, b.y) - 1 > max(t.a.y, t.b.y)) continue;
        if (dss(a, b, t.a, t.b) < CL + hw + t.hw - 1e-6) { if (t.locked || !ht) return false; ht->push_back(i); } }
    for (size_t i = 0; i < via.size(); i++) { auto &v = via[i];
        if (!v.alive || v.net == net) continue;
        if (dps(v.c, a, b) < CL + hw + VIA_R - 1e-6) { if (v.locked || !hv) return false; hv->push_back(i); } }
    return true;
}
static bool via_ok(int net, P2 c, vector<int> *ht, vector<int> *hv) {
    for (auto &e : edges) if (dps(c, e.a, e.b) < EDGE_CL + VIA_R - 1e-6) return false;
    for (auto &p : pads) {
        double d = dpr(c, p);
        if (p.drill > 0 && hypot(c.x - p.c.x, c.y - p.c.y) - p.drill < HOLE_CL + VIA_H) return false;
        if (p.net == net) { if (d < VIA_R) return false; continue; }      // no via in a pad
        if (d < (p.net < 0 ? HOLE_CL : CL) + VIA_R - 1e-6) return false;
    }
    for (size_t i = 0; i < trk.size(); i++) { auto &t = trk[i];
        if (!t.alive || t.net == net) continue;
        if (dps(c, t.a, t.b) < CL + VIA_R + t.hw - 1e-6) { if (t.locked || !ht) return false; ht->push_back(i); } }
    for (size_t i = 0; i < via.size(); i++) { auto &v = via[i]; if (!v.alive) continue;
        double d = hypot(c.x - v.c.x, c.y - v.c.y);
        if (v.net == net) { if (d < 2 * VIA_H + HOLE_CL) return false; continue; }
        if (d < CL + 2 * VIA_R - 1e-6) { if (v.locked || !hv) return false; hv->push_back(i); } }
    return true;
}

// ---- connectivity of one net
struct Cluster { vector<int> p, t, v; bool plane = false; };
static bool strict_joins = false;                 // true: centre lines must meet, overlapping copper is not enough
static bool tt(const Trk &a, const Trk &b) {
    if (a.layer != b.layer) return false;
    if (strict_joins) return min(min(dps(a.a, b.a, b.b), dps(a.b, b.a, b.b)), min(dps(b.a, a.a, a.b), dps(b.b, a.a, a.b))) < 0.005;
    return dps(a.a, b.a, b.b) < b.hw || dps(a.b, b.a, b.b) < b.hw || dps(b.a, a.a, a.b) < a.hw || dps(b.b, a.a, a.b) < a.hw;
}
static bool tv(const Trk &t, const Via &v) {
    if (strict_joins) return dps(v.c, t.a, t.b) < 0.005;
    return hypot(t.a.x - v.c.x, t.a.y - v.c.y) < VIA_R || hypot(t.b.x - v.c.x, t.b.y - v.c.y) < VIA_R || dps(v.c, t.a, t.b) < t.hw; }
static bool tp(const Trk &t, const Pad &p) { return (p.mask >> t.layer & 1) && (dpr(t.a, p) < 0 || dpr(t.b, p) < 0 || dps(p.c, t.a, t.b) < t.hw); }
static vector<Cluster> clusters(int net) {
    vector<int> P, T, V;
    for (size_t i = 0; i < pads.size(); i++) if (pads[i].net == net) P.push_back(i);
    for (size_t i = 0; i < trk.size(); i++) if (trk[i].alive && trk[i].net == net) T.push_back(i);
    for (size_t i = 0; i < via.size(); i++) if (via[i].alive && via[i].net == net) V.push_back(i);
    int np = P.size(), nt = T.size(), nv = V.size(), n = np + nt + nv + 1; bool plane = nets[net].plane;
    vector<int> u(n); iota(u.begin(), u.end(), 0);
    auto f = [&](int a) { while (u[a] != a) a = u[a] = u[u[a]]; return a; };
    auto J = [&](int a, int b) { u[f(a)] = f(b); };
    for (int i = 0; i < nt; i++) {
        for (int j = 0; j < i; j++) if (tt(trk[T[i]], trk[T[j]])) J(np + i, np + j);
        for (int j = 0; j < np; j++) if (tp(trk[T[i]], pads[P[j]])) J(np + i, j);
        for (int j = 0; j < nv; j++) if (tv(trk[T[i]], via[V[j]])) J(np + i, np + nt + j);
    }
    for (int i = 0; i < np; i++) {
        for (int j = 0; j < nv; j++) if (dpr(via[V[j]].c, pads[P[i]]) < 0) J(i, np + nt + j);
        for (int j = 0; j < i; j++) { auto &a = pads[P[i]], &b = pads[P[j]];       // overlapping pads (vias in an exposed pad)
            if ((a.mask & b.mask) && fabs(a.c.x - b.c.x) < a.hx + b.hx && fabs(a.c.y - b.c.y) < a.hy + b.hy) J(i, j); }
        if (plane && pads[P[i]].drill > 0) J(i, n - 1);
    }
    if (plane) for (int j = 0; j < nv; j++) J(np + nt + j, n - 1);
    map<int, Cluster> m;
    for (int i = 0; i < np; i++) m[f(i)].p.push_back(P[i]);
    for (int i = 0; i < nt; i++) m[f(np + i)].t.push_back(T[i]);
    for (int i = 0; i < nv; i++) m[f(np + nt + i)].v.push_back(V[i]);
    if (plane) m[f(n - 1)].plane = true;
    vector<Cluster> out; for (auto &k : m) if (k.second.p.size() || k.second.plane) out.push_back(k.second);
    return out;
}
static void prune(int net) {                      // drop dead ends, piece by piece
    bool again = true; size_t n0 = clusters(net).size();
    while (again) {
        again = false;
        vector<int> T, V;
        for (size_t i = 0; i < trk.size(); i++) if (trk[i].alive && trk[i].net == net) T.push_back(i);
        for (size_t i = 0; i < via.size(); i++) if (via[i].alive && via[i].net == net) V.push_back(i);
        for (int i : T) { auto &t = trk[i]; if (t.locked) continue;
            bool both = true;
            for (P2 e : {t.a, t.b}) { bool on = false;
                for (int j : T) if (j != i && trk[j].alive && trk[j].layer == t.layer && dps(e, trk[j].a, trk[j].b) < max(trk[j].hw, 0.02)) { on = true; break; }
                if (!on) for (int j : V) if (via[j].alive && hypot(e.x - via[j].c.x, e.y - via[j].c.y) < VIA_R) { on = true; break; }
                if (!on) for (auto &p : pads) if (p.net == net && (p.mask >> t.layer & 1) && dpr(e, p) < 0) { on = true; break; }
                both &= on; }
            if (!both) { t.alive = false; if (clusters(net).size() > n0) t.alive = true; else again = true; } }
        for (int j : V) { auto &v = via[j]; if (v.locked) continue;
            int m = nets[net].plane ? 8 : 0;
            for (int i : T) if (trk[i].alive && tv(trk[i], v)) m |= 1 << trk[i].layer;
            for (auto &p : pads) if (p.net == net && dpr(v.c, p) < 0) m |= p.mask;
            if (bit_count(m) < 2) { v.alive = false; if (clusters(net).size() > n0) v.alive = true; else again = true; } }
    }
}

static size_t joins(int net) {                    // both counts in one number: neither may grow
    size_t a = clusters(net).size(); strict_joins = true; size_t b = clusters(net).size(); strict_joins = false; return a * 10000 + b;
}
static void trim(int net) {                       // cut off what sticks out past the last contact
    for (size_t i = 0; i < trk.size(); i++) { auto &t = trk[i]; if (!t.alive || t.locked || t.net != net) continue;
        for (int side = 0; side < 2; side++) {
            P2 e = side ? t.b : t.a, o = side ? t.a : t.b; bool on = false; double L = hypot(e.x - o.x, e.y - o.y), best = L;
            if (L < 1e-6) continue;
            auto cand = [&](P2 q) { double d = hypot(q.x - e.x, q.y - e.y); if (dps(q, e, o) < 0.005 && d < best) best = d; };
            for (size_t j = 0; j < trk.size() && !on; j++) { auto &u = trk[j]; if (j == i || !u.alive || u.net != net || u.layer != t.layer) continue;
                if (dps(e, u.a, u.b) < 0.005) on = true;
                cand(u.a); cand(u.b);
                double d1 = crs(u.a, u.b, e), d2 = crs(u.a, u.b, o);
                if (d1 * d2 < 0) { double k = d1 / (d1 - d2); P2 q = {e.x + k * (o.x - e.x), e.y + k * (o.y - e.y)}; if (dps(q, u.a, u.b) < 0.005) cand(q); } }
            for (auto &v : via) if (v.alive && v.net == net) { if (hypot(e.x - v.c.x, e.y - v.c.y) < VIA_R) on = true; cand(v.c); }
            for (auto &p : pads) if (p.net == net && (p.mask >> t.layer & 1)) { if (dpr(e, p) < 0) on = true; cand(p.c); }
            if (on || best >= L - 1e-6) continue;
            Trk old = t; P2 q = {e.x + best / L * (o.x - e.x), e.y + best / L * (o.y - e.y)}; size_t n = joins(net);
            (side ? t.b : t.a) = q; if (joins(net) > n) t = old; } }
}
static void merge(int net) {                      // straight pieces end to end become one
    for (bool again = true; again;) { again = false; vector<int> T;
        for (size_t i = 0; i < trk.size(); i++) if (trk[i].alive && !trk[i].locked && trk[i].net == net) T.push_back(i);
        for (int i : T) for (int j : T) { auto &a = trk[i], &b = trk[j]; if (i == j || !a.alive || !b.alive || a.layer != b.layer || fabs(a.hw - b.hw) > 1e-6) continue;
            for (int s = 0; s < 4; s++) { P2 m = s & 1 ? a.b : a.a, x = s & 1 ? a.a : a.b, m2 = s & 2 ? b.b : b.a, y = s & 2 ? b.a : b.b;
                if (hypot(m.x - m2.x, m.y - m2.y) > 1e-6) continue;
                if (fabs(crs(x, m, y)) > 1e-7 || (x.x - m.x) * (y.x - m.x) + (x.y - m.y) * (y.y - m.y) > 0) continue;
                a.a = x; a.b = y; b.alive = false; again = true; break; } } }
}
static P2 foot(P2 p, P2 a, P2 b) {
    double dx = b.x - a.x, dy = b.y - a.y, L = dx * dx + dy * dy, t = L > 0 ? ((p.x - a.x) * dx + (p.y - a.y) * dy) / L : 0;
    t = max(0.0, min(1.0, t)); return {a.x + t * dx, a.y + t * dy};
}
static void bridge(int net) {                     // a short piece wherever two tracks only overlap
    vector<Trk> add;
    for (size_t i = 0; i < trk.size(); i++) for (size_t j = 0; j < trk.size(); j++) { auto &a = trk[i], &b = trk[j];
        if (i == j || !a.alive || !b.alive || a.net != net || b.net != net || !tt(a, b)) continue;
        strict_joins = true; bool met = tt(a, b); strict_joins = false; if (met) continue;
        for (P2 e : {a.a, a.b}) if (dps(e, b.a, b.b) < b.hw) { P2 q = foot(e, b.a, b.b);
            if (seg_ok(net, a.layer, e, q, min(a.hw, b.hw), nullptr, nullptr)) add.push_back({net, a.layer, e, q, min(a.hw, b.hw), false, true}); } }
    for (auto &v : via) if (v.alive && v.net == net) for (auto &t : trk) { if (!t.alive || t.net != net || !tv(t, v) || dps(v.c, t.a, t.b) < 0.005) continue;
        P2 q = foot(v.c, t.a, t.b); if (seg_ok(net, t.layer, q, v.c, t.hw, nullptr, nullptr)) add.push_back({net, t.layer, q, v.c, t.hw, false, true}); }
    trk.insert(trk.end(), add.begin(), add.end());
}
static void fill_necks(int net) {                 // a via that only grazes a pad of its net: close the gap with a track
    for (auto &v : via) if (v.alive && v.net == net) for (auto &p : pads) {
        if (p.net != net || !(p.mask & 4) || p.drill > 0) continue;
        double d = dpr(v.c, p); if (d <= 0 || d >= VIA_R + 0.05) continue;
        double in = min(0.15, min(p.hx, p.hy)); P2 q = {max(p.c.x - p.hx + in, min(p.c.x + p.hx - in, v.c.x)), max(p.c.y - p.hy + in, min(p.c.y + p.hy - in, v.c.y))};
        if (seg_ok(net, 2, v.c, q, 0.1, nullptr, nullptr)) trk.push_back({net, 2, v.c, q, 0.1, false, true}); }
}
static void tidy(int net) {                       // drop what the net does not need: shortest pieces first, then vias
    bridge(net); size_t n0 = joins(net); vector<int> T;
    for (size_t i = 0; i < trk.size(); i++) if (trk[i].alive && !trk[i].locked && trk[i].net == net) T.push_back(i);
    auto len = [](int i) { return hypot(trk[i].a.x - trk[i].b.x, trk[i].a.y - trk[i].b.y); };
    sort(T.begin(), T.end(), [&](int a, int b) { return len(a) < len(b); });
    for (int i : T) { trk[i].alive = false; if (joins(net) > n0) trk[i].alive = true; }
    for (auto &v : via) if (v.alive && !v.locked && v.net == net) { v.alive = false; if (joins(net) > n0) v.alive = true; }
    trim(net); merge(net); prune(net);
}

// ---- search
static int bx0, by0, bw, bh;                      // search box, cells
static vector<uint8_t> hard_t, hard_v, soft_t, soft_v;
static inline P2 pos(int i, int j) { return {X0 + i * G, Y0 + j * G}; }
template <class F> static void raster(double xa, double ya, double xb, double yb, double r, F f) {
    int i0 = max(bx0, (int)ceil((xa - r - X0) / G)), i1 = min(bx0 + bw - 1, (int)floor((xb + r - X0) / G));
    int j0 = max(by0, (int)ceil((ya - r - Y0) / G)), j1 = min(by0 + bh - 1, (int)floor((yb + r - Y0) / G));
    for (int j = j0; j <= j1; j++) for (int i = i0; i <= i1; i++) f(pos(i, j), (size_t)(j - by0) * bw + (i - bx0));
}
static void maps(int net, double hw) {
    size_t A = (size_t)bw * bh;
    hard_t.assign(A * NL, 0); soft_t.assign(A * NL, 0); hard_v.assign(A, 0); soft_v.assign(A, 0);
    for (auto &p : pads) {
        double c = p.net < 0 ? HOLE_CL : CL, rt = c + hw + EPS, rv = c + VIA_R + EPS;
        raster(p.c.x - p.hx, p.c.y - p.hy, p.c.x + p.hx, p.c.y + p.hy, max(rt, rv), [&](P2 q, size_t k) {
            double d = dpr(q, p);
            if (p.net == net) { if (d < VIA_R + EPS) hard_v[k] = 1; return; }
            if (d < rt) for (int l = 0; l < NL; l++) if (p.net < 0 || p.mask >> l & 1) hard_t[l * A + k] = 1;
            if (d < rv) hard_v[k] = 1; });
        if (p.drill > 0) raster(p.c.x, p.c.y, p.c.x, p.c.y, p.drill + HOLE_CL + VIA_H + EPS, [&](P2 q, size_t k) {
            if (hypot(q.x - p.c.x, q.y - p.c.y) < p.drill + HOLE_CL + VIA_H + EPS) hard_v[k] = 1; });
    }
    for (auto &e : edges) raster(min(e.a.x, e.b.x), min(e.a.y, e.b.y), max(e.a.x, e.b.x), max(e.a.y, e.b.y), EDGE_CL + VIA_R + EPS, [&](P2 q, size_t k) {
        double d = dps(q, e.a, e.b);
        if (d < EDGE_CL + hw + EPS) for (int l = 0; l < NL; l++) hard_t[l * A + k] = 1;
        if (d < EDGE_CL + VIA_R + EPS) hard_v[k] = 1; });
    for (auto &t : trk) { if (!t.alive || t.net == net) continue;
        double rt = CL + hw + t.hw + EPS, rv = CL + VIA_R + t.hw + EPS;
        raster(min(t.a.x, t.b.x), min(t.a.y, t.b.y), max(t.a.x, t.b.x), max(t.a.y, t.b.y), max(rt, rv), [&](P2 q, size_t k) {
            double d = dps(q, t.a, t.b);
            if (d < rt) (t.locked ? hard_t : soft_t)[t.layer * A + k] = 1;
            if (d < rv) (t.locked ? hard_v : soft_v)[k] = 1; }); }
    for (auto &v : via) { if (!v.alive) continue;
        double rt = CL + hw + VIA_R + EPS, rv = v.net == net ? 2 * VIA_H + HOLE_CL + EPS : CL + 2 * VIA_R + EPS;
        raster(v.c.x, v.c.y, v.c.x, v.c.y, max(rt, rv), [&](P2 q, size_t k) {
            double d = hypot(q.x - v.c.x, q.y - v.c.y);
            if (d < rv) (v.locked || v.net == net ? hard_v : soft_v)[k] = 1;
            if (v.net != net && d < rt) for (int l = 0; l < NL; l++) (v.locked ? hard_t : soft_t)[l * A + k] = 1; }); }
}
static void cells(const Cluster &c, vector<uint32_t> &out) {
    size_t A = (size_t)bw * bh;
    for (int i : c.p) { auto &p = pads[i]; double in = min(0.06, min(p.hx, p.hy) * 0.5); bool any = false;
        raster(p.c.x - p.hx, p.c.y - p.hy, p.c.x + p.hx, p.c.y + p.hy, 0, [&](P2 q, size_t k) {
            if (dpr(q, p) <= -in) { any = true; for (int l = 0; l < NL; l++) if (p.mask >> l & 1) out.push_back(l * A + k); } });
        (void)any; }
    for (int i : c.t) { auto &t = trk[i];
        raster(min(t.a.x, t.b.x), min(t.a.y, t.b.y), max(t.a.x, t.b.x), max(t.a.y, t.b.y), 0.04, [&](P2 q, size_t k) {
            if (dps(q, t.a, t.b) < 0.036) out.push_back(t.layer * A + k); }); }
    for (int i : c.v) { auto &v = via[i];
        raster(v.c.x, v.c.y, v.c.x, v.c.y, 0.1, [&](P2 q, size_t k) {
            if (hypot(q.x - v.c.x, q.y - v.c.y) < 0.1) for (int l = 0; l < NL; l++) out.push_back(l * A + k); }); }
}
static void grow(const Cluster &c, double &xa, double &ya, double &xb, double &yb) {
    auto g = [&](P2 p) { xa = min(xa, p.x); ya = min(ya, p.y); xb = max(xb, p.x); yb = max(yb, p.y); };
    for (int i : c.p) g(pads[i].c);
    for (int i : c.t) { g(trk[i].a); g(trk[i].b); }
    for (int i : c.v) g(via[i].c);
}

struct Result { bool ok = false; vector<Trk> t; vector<Via> v; vector<int> ht, hv; };

static Result search(int net, double w, const Cluster &src, const vector<Cluster> &rest, double margin) {
    Result R; double hw = w / 2; bool plane = nets[net].plane;
    double xa = 1e9, ya = 1e9, xb = -1e9, yb = -1e9;
    grow(src, xa, ya, xb, yb);
    double gx0 = 1e9, gy0 = 1e9, gx1 = -1e9, gy1 = -1e9;
    for (auto &c : rest) if (!c.plane) grow(c, gx0, gy0, gx1, gy1);
    if (plane) { gx0 = xa - 8; gy0 = ya - 8; gx1 = xb + 8; gy1 = yb + 8; }
    xa = min(xa, gx0); ya = min(ya, gy0); xb = max(xb, gx1); yb = max(yb, gy1);
    bx0 = max(0, (int)((xa - margin - X0) / G)); by0 = max(0, (int)((ya - margin - Y0) / G));
    bw = min(NX - 1, (int)((xb + margin - X0) / G)) - bx0 + 1; bh = min(NY - 1, (int)((yb + margin - Y0) / G)) - by0 + 1;
    maps(net, hw);
    size_t A = (size_t)bw * bh, S = A * NL;
    vector<uint8_t> goal(S, 0); vector<uint32_t> gs, ss;
    for (auto &c : rest) cells(c, gs);
    for (auto k : gs) goal[k] = 1;
    cells(src, ss);
    int ci0 = (int)((gx0 - X0) / G) - bx0, ci1 = (int)((gx1 - X0) / G) - bx0, cj0 = (int)((gy0 - Y0) / G) - by0, cj1 = (int)((gy1 - Y0) / G) - by0;
    auto h = [&](int i, int j) -> int { if (plane) return 0;
        int dx = max(0, max(ci0 - i, i - ci1) - 1), dy = max(0, max(cj0 - j, j - cj1) - 1); int a = max(dx, dy), b = min(dx, dy);
        return C_STEP * (a - b) + C_DIAG * b; };
    vector<int32_t> dist(S, INT32_MAX); vector<uint32_t> from(S, UINT32_MAX);
    deque<vector<uint32_t>> Q; int base = 0; size_t live = 0;
    auto push = [&](uint32_t s, int g, uint32_t fr) {
        if (g >= dist[s]) return; dist[s] = g; from[s] = fr;
        size_t k = s % A; int fv = g + h(k % bw, k / bw) - base; if (fv < 0) fv = 0;
        while ((int)Q.size() <= fv) Q.emplace_back(); Q[fv].push_back(s); live++; };
    base = INT32_MAX; for (auto s : ss) { size_t k = s % A; base = min(base, h(k % bw, k / bw)); }
    if (ss.empty()) return R;
    for (auto s : ss) push(s, 0, s);
    vector<uint8_t> done(S, 0); uint32_t end = UINT32_MAX; bool end_via = false; int best_via = INT32_MAX; uint32_t via_s = 0;
    size_t AH = (size_t)NX * NY;
    auto price = [&](int l, size_t k, bool s) -> int { if (!s) return 0;
        size_t gk = (size_t)(k / bw + by0) * NX + (k % bw + bx0); return (int)(C_STEP * (soft_price + hist[l * AH + gk])); };
    while (live) {
        while (!Q.empty() && Q.front().empty()) { Q.pop_front(); base++; }
        uint32_t s = Q.front().back(); Q.front().pop_back(); live--;
        if (plane && base > best_via) { end = via_s; end_via = true; break; }
        if (done[s]) continue; done[s] = 1;
        if (goal[s]) { end = s; break; }
        int l = s / A; size_t k = s % A; int i = k % bw, j = k / bw, g = dist[s];
        for (int dj = -1; dj <= 1; dj++) for (int di = -1; di <= 1; di++) { if (!di && !dj) continue;
            int a = i + di, b = j + dj; if (a < 0 || b < 0 || a >= bw || b >= bh) continue;
            size_t k2 = (size_t)b * bw + a; uint32_t s2 = l * A + k2; if (done[s2]) continue;
            if (hard_t[s2] && !goal[s2]) continue;
            push(s2, g + (di && dj ? C_DIAG : C_STEP) + price(l, k2, soft_t[s2]), s); }
        if (!hard_v[k]) {
            int vc = C_VIA + 6 * price(l, k, soft_v[k]);
            if (plane && g + vc < best_via) { best_via = g + vc; via_s = s; }
            for (int l2 = 0; l2 < NL; l2++) { uint32_t s2 = l2 * A + k; if (l2 == l || done[s2] || hard_t[s2]) continue;
                push(s2, g + vc + price(l2, k, soft_t[s2]), s); } }
    }
    if (end == UINT32_MAX && best_via < INT32_MAX) { end = via_s; end_via = true; }
    if (end == UINT32_MAX) return R;
    vector<uint32_t> path; for (uint32_t s = end;; s = from[s]) { path.push_back(s); if (from[s] == s) break; }
    reverse(path.begin(), path.end());
    for (auto s : path) { size_t k = s % A; int l = s / A; size_t gk = (size_t)(k / bw + by0) * NX + (k % bw + bx0);
        if (soft_t[s]) hist[l * AH + gk] += 1.0f; }
    auto at = [&](uint32_t s) { size_t k = s % A; return pos(k % bw + bx0, k / bw + by0); };
    // runs per layer, pulled tight where that hits nothing more
    size_t n = path.size(), a = 0;
    while (a < n) {
        size_t b = a; int l = path[a] / A; while (b + 1 < n && (int)(path[b + 1] / A) == l) b++;
        size_t i = a;
        while (i < b) {
            P2 p = at(path[i]); size_t bestj = i + 1; P2 mid = at(path[i + 1]); bool two = false;
            auto clean = [&](P2 u, P2 v) { if (hypot(u.x - v.x, u.y - v.y) < 1e-9) return true; return seg_ok(net, l, u, v, hw, nullptr, nullptr); };
            size_t e = i + 1;                                    // straight run first
            { P2 q1 = at(path[i + 1]); while (e + 1 <= b) { P2 q = at(path[e + 1]); if (fabs((q1.x - p.x) * (q.y - p.y) - (q1.y - p.y) * (q.x - p.x)) > 1e-9) break; e++; } }
            bestj = e; mid = at(path[e]);
            for (size_t j = b; j > e; j = (j - e > 40 ? j - max<size_t>(1, (j - e) / 12) : j - 1)) {
                P2 q = at(path[j]); double dx = q.x - p.x, dy = q.y - p.y, m = min(fabs(dx), fabs(dy));
                P2 d1 = {p.x + copysign(m, dx), p.y + copysign(m, dy)}, d2 = {q.x - copysign(m, dx), q.y - copysign(m, dy)};
                if (clean(p, d1) && clean(d1, q)) { bestj = j; mid = d1; two = true; break; }
                if (clean(p, d2) && clean(d2, q)) { bestj = j; mid = d2; two = true; break; }
            }
            P2 q = at(path[bestj]);
            auto add = [&](P2 u, P2 v) { if (hypot(u.x - v.x, u.y - v.y) > 1e-6) R.t.push_back({net, l, u, v, hw, false, true}); };
            if (two) { add(p, mid); add(mid, q); } else add(p, q);
            i = bestj;
        }
        if (b + 1 < n) R.v.push_back({net, at(path[b]), false, true});
        a = b + 1;
    }
    if (end_via) R.v.push_back({net, at(end), false, true});
    for (auto &t : R.t) if (!seg_ok(net, t.layer, t.a, t.b, t.hw, &R.ht, &R.hv)) return R;
    for (auto &v : R.v) if (!via_ok(net, v.c, &R.ht, &R.hv)) return R;
    R.ok = true; return R;
}

static int open_count(map<int, int> &oc) { int s = 0; for (auto &k : oc) s += k.second; return s; }

int main(int argc, char **argv) {
    ifstream f(argv[1]); string tag; double xa = 1e9, ya = 1e9, xb = -1e9, yb = -1e9;
    while (f >> tag) {
        if (tag == "N") { int id, pl; Net n; f >> id >> n.w >> pl >> n.name; n.plane = pl; nets[id] = n; }
        else if (tag == "P") { Pad p; int r; f >> p.net >> r >> p.c.x >> p.c.y >> p.hx >> p.hy >> p.mask >> p.drill; p.round = r; pads.push_back(p); }
        else if (tag == "T") { Trk t; double w; int k; f >> t.net >> t.layer >> t.a.x >> t.a.y >> t.b.x >> t.b.y >> w >> k; t.hw = w / 2; t.locked = k; t.alive = true; trk.push_back(t); }
        else if (tag == "V") { Via v; int k; f >> v.net >> v.c.x >> v.c.y >> k; v.locked = k; v.alive = true; via.push_back(v); }
        else if (tag == "O") { int n; f >> n; vector<P2> o(n); for (auto &p : o) { f >> p.x >> p.y; xa = min(xa, p.x); ya = min(ya, p.y); xb = max(xb, p.x); yb = max(yb, p.y); }
            for (int i = 0; i < n; i++) edges.push_back({o[i], o[(i + 1) % n]}); outline.push_back(o); }
    }
    int limit = argc > 3 ? atoi(argv[3]) : 1500;
    // grid lines through multiples of G: the QFN pins are on a 0.4 mm pitch, so each pin of
    // a chip lies equally well on the grid
    X0 = floor(xa / G) * G; Y0 = floor(ya / G) * G; NX = (xb - X0) / G + 2; NY = (yb - Y0) / G + 2;
    hist.assign((size_t)NX * NY * NL, 0);
    map<int, int> oc;
    for (auto &k : nets) { prune(k.first); int c = clusters(k.first).size(); if (c > 1) oc[k.first] = c - 1; }
    printf("%zu pads, %zu tracks, %zu vias, %zu nets; %d connections open\n", pads.size(), trk.size(), via.size(), nets.size(), open_count(oc));
    auto bt = trk; auto bv = via; int best = open_count(oc);
    deque<int> q; for (auto &k : oc) q.push_back(k.first);
    int routes = 0, failed = 0;
    while (!q.empty() && routes < limit) {
        int net = q.front(); q.pop_front();
        for (;;) {
            auto c = clusters(net); if (c.size() < 2) { oc.erase(net); break; }
            sort(c.begin(), c.end(), [](const Cluster &a, const Cluster &b) { if (a.plane != b.plane) return b.plane; return a.p.size() + a.t.size() < b.p.size() + b.t.size(); });
            vector<Cluster> rest(c.begin() + 1, c.end());
            Result r; double w0 = nets[net].w;
            for (double w : {w0, 0.2, 0.15, 0.127}) { if (w > w0) continue;
                for (double m : {6.0, 25.0}) { r = search(net, w, c[0], rest, m); if (r.ok) break; }
                if (r.ok) break; }
            routes++;
            if (!r.ok) { failed++; oc[net] = c.size() - 1; printf("  no path for %s\n", nets[net].name.c_str()); q.push_back(net); if (failed > 60) routes = limit; break; }
            set<int> hit;
            for (int i : r.ht) { trk[i].alive = false; hit.insert(trk[i].net); }
            for (int i : r.hv) { via[i].alive = false; hit.insert(via[i].net); }
            for (auto &t : r.t) trk.push_back(t);
            for (auto &v : r.v) via.push_back(v);
            for (int m : hit) { prune(m); int cc = clusters(m).size(); if (cc > 1) { if (!oc.count(m)) q.push_back(m); oc[m] = cc - 1; } else oc.erase(m); }
            oc[net] = (int)clusters(net).size() - 1; if (!oc[net]) oc.erase(net);
            int o = open_count(oc); if (o < best) { best = o; bt = trk; bv = via; }
            if (routes % 25 == 0) { soft_price = min(30.0, soft_price + 0.25); printf("%d routes, %d open (best %d), price %.1f\n", routes, o, best, soft_price); fflush(stdout);
                trk.erase(remove_if(trk.begin(), trk.end(), [](const Trk &t) { return !t.alive; }), trk.end());
                via.erase(remove_if(via.begin(), via.end(), [](const Via &v) { return !v.alive; }), via.end()); }
        }
    }
    if (open_count(oc) <= best) { bt = trk; bv = via; best = open_count(oc); }
    trk = bt; via = bv;
    for (auto &k : nets) { prune(k.first); tidy(k.first); if (!k.second.plane) fill_necks(k.first); }
    int open = 0;
    for (auto &k : nets) { int c = clusters(k.first).size(); if (c > 1) { open += c - 1; printf("  open: %s (%d)\n", k.second.name.c_str(), c - 1); } }
    printf("%d routes; %d connections open\n", routes, open);
    ofstream o(argv[2]); o.precision(9);
    for (auto &t : trk) if (t.alive && !t.locked) o << "T " << t.net << ' ' << t.layer << ' ' << t.a.x << ' ' << t.a.y << ' ' << t.b.x << ' ' << t.b.y << ' ' << 2 * t.hw << "\n";
    for (auto &v : via) if (v.alive && !v.locked) o << "V " << v.net << ' ' << v.c.x << ' ' << v.c.y << "\n";
    return open ? 2 : 0;
}
