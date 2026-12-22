#pragma once
#include <cmath>
#include <algorithm>
#include <vector>
#include <string>
#include <sstream>
#include <map>
#include <utility>

namespace campus
{
struct Box
{
    float x, y, z, w, d, h;
    std::string color;
    int kind, material;
    std::string tag;
    bool open = false;
};
struct Room
{
    int number;
    float x, y, z, doorX, doorY;
};
struct World
{
    int floors = 0, steps = 0;
    float height = 0, a = 0, b = 0, c = 0;
    std::vector<Box> boxes;
    std::vector<Room> rooms;
    std::map<std::pair<int, int>, std::vector<int>> grid;
    float x = 0, y = 0, z = 0, yaw = 0, pitch = 0, eye = 1.62f;
    static constexpr float radius = .24f, tall = 1.78f;
    static int cell(float x) { return int(std::floor(x / 3)); }
    bool load(std::istream &in)
    {
        std::string magic;
        int nr, nb;
        if (!(in >> magic >> floors >> height >> a >> b >> c >> steps >> nr >> nb) || magic != "AS1" ||
            nr < 1 || nr > 1000 || nb < 1 || nb > 300000 || floors < 1 || height < 3 || steps < 1)
            return false;
        rooms.resize(nr);
        boxes.assign(nb, Box{});
        grid.clear();
        for (auto &r : rooms)
            if (!(in >> r.number >> r.x >> r.y >> r.z >> r.doorX >> r.doorY))
                return false;
        for (int i = 0; i < nb; i++)
        {
            auto &o = boxes[i];
            if (!(in >> o.x >> o.y >> o.z >> o.w >> o.d >> o.h >> o.color >> o.kind >> o.material >> o.tag) ||
                o.color.size() != 6 || o.w <= 0 || o.d <= 0 || o.h <= 0 || o.w > 500 || o.d > 500 ||
                std::abs(o.x) > 500 || std::abs(o.y) > 500)
                return false;
            if (o.kind < 1 || o.kind > 3)
                continue;
            for (int u = cell(o.x - o.w / 2 - radius); u <= cell(o.x + o.w / 2 + radius); ++u)
                for (int v = cell(o.y - o.d / 2 - radius); v <= cell(o.y + o.d / 2 + radius); ++v)
                    grid[{u, v}].push_back(i);
        }
        reset();
        return true;
    }
    void reset()
    {
        x = 0;
        y = -b - 29;
        z = 0;
        eye = 1.62f;
        yaw = 0;
        pitch = .15f;
    }
    static bool overlaps(const Box &o, float px, float py)
    {
        return std::abs(px - o.x) < o.w / 2 + radius && std::abs(py - o.y) < o.d / 2 + radius;
    }
    // A grounded controller. Reject unsupported drops and obstacles above step height.
    bool moveTo(float px, float py)
    {
        if (std::abs(px) > 88 || std::abs(py) > 79)
            return false;
        auto it = grid.find({cell(px), cell(py)});
        if (it == grid.end())
            return false;
        float ground = z - .30f;
        for (int index : it->second)
        {
            auto &o = boxes[index];
            if (o.open || !overlaps(o, px, py))
                continue;
            float top = o.z + o.h / 2;
            if (top <= z + .221f)
            {
                if (top > ground)
                    ground = top;
            }
            else if (o.z - o.h / 2 < z + tall)
                return false;
        }
        if (ground < z - .23f)
            return false;
        x = px;
        y = py;
        z = ground;
        return true;
    }
    void walk(float forward, float right, float distance, float dt)
    {
        float norm = std::sqrt(forward * forward + right * right);
        if (norm > 0)
        {
            int n = int(distance / .045f) + 1;
            float dx = (forward * std::sin(yaw) + right * std::cos(yaw)) * distance / (norm * n);
            float dy = (forward * std::cos(yaw) - right * std::sin(yaw)) * distance / (norm * n);
            for (int i = 0; i < n; i++)
            {
                if (dx)
                    moveTo(x + dx, y);
                if (dy)
                    moveTo(x, y + dy);
            }
        }
        eye += (z + 1.62f - eye) * (1 - std::exp(-dt * 19));
    }
    int target() const
    {
        int found = -1;
        float best = 2.25f;
        for (int i = 0; i < int(boxes.size()); ++i)
        {
            auto &o = boxes[i];
            if (o.kind != 2 && o.kind != 3)
                continue;
            if (eye < o.z - o.h / 2 - .12f || eye > o.z + o.h / 2 + .12f)
                continue;
            float dx = o.x - x, dy = o.y - y, d = std::sqrt(dx * dx + dy * dy);
            float front = dx * std::sin(yaw) + dy * std::cos(yaw);
            if (d < best && (front > .52f * d || d < .52f))
            {
                best = d;
                found = i;
            }
        }
        return found;
    }
    bool toggle(int i)
    {
        if (i < 0 || i >= int(boxes.size()))
            return false;
        auto &o = boxes[i];
        if ((o.kind != 2 && o.kind != 3) || (o.open && overlaps(o, x, y)))
            return false;
        o.open = !o.open;
        return true;
    }
};
} // namespace campus
