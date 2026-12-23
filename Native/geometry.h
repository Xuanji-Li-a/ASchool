#pragma once
#include "../Source/ASchool/Walk.h"
#include <DirectXMath.h>
#include <cstdlib>
using namespace DirectX;
using campus::Box;
using campus::World;
using F3 = XMFLOAT3;
struct Vertex
{
    F3 p, n, c;
    XMFLOAT2 uv;
    float mat;
};
struct Mesh
{
    std::vector<Vertex> solid, glass;
    std::map<std::string, int> atlas;
    static F3 rgb(std::string hex)
    {
        auto c = std::strtol(hex.c_str(), nullptr, 16);
        return {float((c >> 16) & 255) / 255, float((c >> 8) & 255) / 255, float(c & 255) / 255};
    }
    void tree(const Box &o)
    {
        auto col = rgb(o.color);
        auto point = [&](int i, int j) {
            float a = i * XM_2PI / 9, b = (j / 6.f - .5f) * XM_PI;
            F3 n{cosf(a) * cosf(b), sinf(a) * cosf(b), sinf(b)};
            float r = .5f + .056f * sinf((i % 9) * 13.f + j * 4 + o.x);
            return Vertex{{o.x + o.w * n.x * r, o.y + o.d * n.y * r, o.z + o.h * n.z * r}, n, col, {}, 5};
        };
        for (int i = 0; i < 9; i++)
            for (int j = 0; j < 6; j++)
            {
                auto a = point(i, j), b = point(i + 1, j), c = point(i + 1, j + 1), d = point(i, j + 1);
                solid.insert(solid.end(), {a, b, c, c, d, a});
            }
    }
    void cube(Box o)
    {
        if (o.kind == 4)
        {
            tree(o);
            return;
        }
        if (o.open)
        {
            if (o.kind == 3)
                return;
            o.x += 1.19f;
            o.y += o.y > 0 ? -.04f : .04f;
        }
        auto &verts = o.material == 6 ? glass : solid;
        auto col = rgb(o.color);
        for (int axis = 0; axis < 3; axis++)
            for (int sign : {-1, 1})
            {
                if (o.material == 6 && (axis != 1 || sign != 1))
                    continue;
                const bool label = (axis == 1 && o.kind == 5) || (axis == 0 && o.kind == 6);
                for (int i : {0, 1, 2, 2, 3, 0})
                {
                    float u = (i == 1 || i == 2) ? 1.f : 0.f, v = i >= 2 ? 1.f : 0.f;
                    float p[3] = {}, n[3] = {};
                    p[axis] = n[axis] = float(sign);
                    p[axis == 0 ? 1 : 0] = 2 * u - 1;
                    p[axis == 2 ? 1 : 2] = 2 * v - 1;
                    XMFLOAT2 uv{};
                    if (label)
                    {
                        if (!atlas.count(o.tag))
                            atlas[o.tag] = int(atlas.size());
                        int t = atlas.at(o.tag);
                        bool flip = axis == 1 ? sign > 0 : sign < 0;
                        uv = {((t % 8) + (flip ? 1 - u : u)) / 8, ((t / 8) + 1 - v) / 24};
                    }
                    verts.push_back({{o.x + p[0] * o.w / 2, o.y + p[1] * o.d / 2, o.z + p[2] * o.h / 2},
                                     {n[0], n[1], n[2]},
                                     col,
                                     uv,
                                     label ? 10.f : float(o.material)});
                }
            }
    }
    void build(const World &w)
    {
        solid.clear();
        glass.clear();
        for (auto &o : w.boxes)
        {
            if (o.pocket && o.open)
                continue;
            cube(o);
            if (o.kind == 2)
            {
                auto handle = o;
                handle.kind = 0;
                handle.open = false;
                handle.material = 0;
                const bool vertical = o.d > o.w;
                if (vertical)
                    handle.y -= .41f;
                else
                    handle.x += o.open ? .78f : -.41f;
                handle.z -= .11f;
                handle.w = vertical ? .21f : .042f;
                handle.d = vertical ? .042f : .21f;
                handle.h = .29f;
                handle.color = "e3c388";
                cube(handle);
            }
        }
    }
};
