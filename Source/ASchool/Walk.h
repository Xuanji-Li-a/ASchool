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
inline constexpr float lookSensitivity = .0022f / 3.f;
// Geometry stays in building coordinates. Only spatial queries cross this boundary.
struct Placement
{
    std::string id, type;
    float x=0, y=0, z=0, angle=0, cosine=1, sine=0;
    float a=0, b=0, hall=0, height=0;
    int floors=0, firstBox=0, endBox=0, firstRoom=0, endRoom=0;
    float scaleZ=1;
    // Distance to the rotated footprint, including the stair towers.
    float distance(float u,float v) const
    {
        const float du=std::max(0.f,std::abs(lx(u,v))-a-4.3f);
        const float dv=std::max(0.f,std::abs(ly(u,v))-b);
        return std::sqrt(du*du+dv*dv);
    }
    float gx(float u,float v) const { return x+cosine*u+sine*v; }
    float gy(float u,float v) const { return y-sine*u+cosine*v; }
    float lx(float u,float v) const { return cosine*(u-x)-sine*(v-y); }
    float ly(float u,float v) const { return sine*(u-x)+cosine*(v-y); }
};
struct Box
{
    float x, y, z, w, d, h;
    std::string color;
    int kind, material;
    std::string tag;
    bool open = false;
    bool pocket = false;
    int site=0;
};
struct Room
{
    int number;
    float x, y, z, doorX, doorY;
    float width, depth;
    int site=0;
};
struct World
{
    int floors = 0, steps = 0;
    bool planned = false;
    float height = 0, a = 0, b = 0, c = 0;
    std::vector<Box> boxes;
    std::vector<Room> rooms;
    std::vector<Placement> sites;
    float spawnX=0, spawnY=0, spawnYaw=0;
    bool multi=false, streaming=false;
    float loadDistance=38, unloadDistance=50;
    float coverage(float distanceToWall) const
    {
        const float t=std::clamp((distanceToWall/loadDistance-.70f)/.25f,0.f,1.f);
        return t*t*(3.f-2.f*t);
    }
    bool wantsDetail(int site,bool requested) const
    {
        return sites[site].distance(x,y) <= (requested ? unloadDistance : loadDistance);
    }
    std::map<std::pair<int, int>, std::vector<int>> grid, nearby;
    float x = 0, y = 0, z = 0, yaw = 0, pitch = 0, eye = 1.62f;
    static constexpr float radius = .24f, tall = 1.78f;
    static int cell(float x) { return int(std::floor(x / 3)); }
    bool load(std::istream &in)
    {
        std::string magic;
        int count=0;
        multi=(in >> std::ws).peek()=='C';
        if (multi && (!(in >> magic >> count >> spawnX >> spawnY >> spawnYaw)
            || (magic!="CAMPUS1" && magic!="CAMPUS2") || count<1 || count>32))
            return false;
        streaming=magic=="CAMPUS2";
        if (streaming && (!(in >> loadDistance >> unloadDistance) || loadDistance<12 ||
            unloadDistance<loadDistance+5 || unloadDistance>130)) return false;
        rooms.clear();
        boxes.clear();
        grid.clear();
        nearby.clear();
        sites.assign(count+1,Placement{});
        for (int i=0; i<=count; ++i)
        {
            auto& p=sites[i];
            if (i)
            {
                if (!(in >> p.id >> p.type >> p.x >> p.y >> p.z >> p.angle) ||
                    (p.type!="teaching" && p.type!="dorm") || std::abs(p.x)>175 ||
                    std::abs(p.y)>165 || p.z<0 || p.z>3 || std::abs(p.angle)>360)
                    return false;
                if (streaming && (!(in >> p.scaleZ) || p.scaleZ<.9f || p.scaleZ>1.1f)) return false;
                p.cosine=std::cos(p.angle*.01745329252f);
                p.sine=std::sin(p.angle*.01745329252f);
            }
            p.firstBox=int(boxes.size());
            p.firstRoom=int(rooms.size());
            if (!readSection(in,i))
                return false;
            p.endBox=int(boxes.size());
            p.endRoom=int(rooms.size());
        }
        reset();
        return true;
    }
    bool readSection(std::istream& in,int site)
    {
        std::string magic;
        auto &p=sites[site];
        const bool yard=multi && !site;
        int sectionSteps;
        int nr, nb;
        if (!(in >> magic >> p.floors >> p.height >> p.a >> p.b >> p.hall >> sectionSteps >> nr >> nb) ||
            (magic != "AS1" && magic != "AS2") ||
            (yard ? nr!=0 : nr<1) || nr>1000 || nb<1 || nb>300000 || p.floors<1 || p.height<3 || sectionSteps<1)
            return false;
        const bool custom = magic == "AS2";
        if (site==(multi ? 1 : 0))
        {
            planned=custom;
            floors=p.floors; steps=sectionSteps; height=p.height;
            a=p.a; b=p.b; c=p.hall;
        }
        const int first=int(rooms.size());
        for (int j=0;j<nr;++j)
        {
            auto& r=rooms.emplace_back();
            r.site=site;
            if (!(in >> r.number >> r.x >> r.y >> r.z >> r.doorX >> r.doorY))
                return false;
            if (custom)
            {
                if (!(in >> r.width >> r.depth) || r.width <= 0 || r.depth <= 0 ||
                    std::abs(r.x)+r.width/2 > p.a+.001f || std::abs(r.y)+r.depth/2 > p.b+.001f)
                    return false;
            }
            else
            {
                r.width = (p.a+rooms[first].x)*2;
                r.depth = p.b-p.hall;
            }
        }
        for (int i = 0; i < nb; i++)
        {
            const int index=int(boxes.size());
            auto &o=boxes.emplace_back();
            o.site=site;
            if (!(in >> o.x >> o.y >> o.z >> o.w >> o.d >> o.h >> o.color >> o.kind >> o.material >> o.tag) ||
                o.color.size() != 6 || o.w <= 0 || o.d <= 0 || o.h <= 0 || o.w > 500 || o.d > 500 ||
                std::abs(o.x) > 500 || std::abs(o.y) > 500)
                return false;
            // Custom doors are centred on the opening. Standard doors slide
            // along the corridor face, 13 cm outside the partition.
            if (custom && o.kind==2)
                for (int j=first;j<first+nr;++j)
                    if (rooms[j].doorX==o.x && rooms[j].doorY==o.y && std::abs(o.z-rooms[j].z-o.h*.5f)<.01f)
                    {
                        o.pocket=true;
                        break;
                    }
            if (o.kind < 1 || o.kind > 3)
                continue;
            const float cx=p.gx(o.x,o.y), cy=p.gy(o.x,o.y);
            const float u=o.w*.5f+radius, v=o.d*.5f+radius;
            const float ex=std::abs(p.cosine)*u+std::abs(p.sine)*v;
            const float ey=std::abs(p.sine)*u+std::abs(p.cosine)*v;
            for (int col=cell(cx-ex);col<=cell(cx+ex);++col)
                for (int row=cell(cy-ey);row<=cell(cy+ey);++row)
                    grid[{col,row}].push_back(index);
            if (o.kind==2 || o.kind==3)
                for (int col=cell(cx-2.25f);col<=cell(cx+2.25f);++col)
                    for (int row=cell(cy-2.25f);row<=cell(cy+2.25f);++row)
                        nearby[{col,row}].push_back(index);
        }
        return true;
    }
    const Room *roomAt(float px, float py, float pz, int site=0) const
    {
        for (const auto &r : rooms)
            if (r.site==site && std::abs(pz-r.z)<.3f && std::abs(px-r.x)<r.width/2 && std::abs(py-r.y)<r.depth/2)
                return &r;
        return nullptr;
    }
    void reset()
    {
        x = multi ? spawnX : 0;
        y = multi ? spawnY : -b - 29;
        z = 0;
        eye = 1.62f;
        yaw = multi ? spawnYaw*.01745329252f : 0;
        pitch = .15f;
    }
    bool overlaps(const Box &o, float u, float v) const
    {
        const auto& p=sites[o.site];
        const float px=p.lx(u,v), py=p.ly(u,v);
        return std::abs(px - o.x) < o.w / 2 + radius && std::abs(py - o.y) < o.d / 2 + radius;
    }
    // A grounded controller. Reject unsupported drops and obstacles above step height.
    bool moveTo(float px, float py)
    {
        if (std::abs(px) > (multi ? 178 : 88) || std::abs(py) > (multi ? 168 : 79))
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
            float top = sites[o.site].z + o.z + o.h / 2;
            if (top <= z + .221f)
            {
                if (top > ground)
                    ground = top;
            }
            else if (top - o.h < z + tall)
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
        auto it=nearby.find({cell(x),cell(y)});
        if (it==nearby.end()) return -1;
        for (int i : it->second)
        {
            const auto& o=boxes[i];
            const auto& p=sites[o.site];
            if (std::abs(eye-p.z-o.z)>o.h*.5f+.12f) continue;
            float dx = p.gx(o.x,o.y) - x, dy = p.gy(o.x,o.y) - y, d = std::sqrt(dx * dx + dy * dy);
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
