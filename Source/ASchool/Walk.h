#pragma once
#include <cmath>
#include <array>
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
struct Crossing
{
    int axis;
    float along, across, span, breadth;
};
struct River
{
    std::string id,bank;
    float width,depth,water,margin;
    std::vector<Crossing> bridges;
};
struct Point {float x,y;};
struct Lake
{
    std::string id;
    Point center{};
    float depth=0,water=0;
    float minX=2500, minY=2500, maxX=-2500, maxY=-2500;
    std::vector<Point> rim;
    bool contains(float u,float v) const
    {
        if (u<minX || u>maxX || v<minY || v>maxY) return false;
        bool inside=false;
        Point prev=rim.back();
        for (Point p:rim)
        {
            if ((prev.y>v)!=(p.y>v) && u<prev.x+(p.x-prev.x)*(v-prev.y)/(p.y-prev.y))
                inside=!inside;
            prev=p;
        }
        return inside;
    }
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
    float limitX=178, limitY=168, turfZ=0;
    bool turf=false;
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
    std::vector<River> rivers;
    using Strip=std::array<Point,4>;
    std::map<std::pair<int,int>,std::vector<Strip>> riverGrid;
    std::vector<Lake> lakes;
    bool readLakes(std::istream& in)
    {
        int count;
        if (!(in>>count) || count<0 || count>4) return false;
        for (int j=0;j<count;++j)
        {
            auto& lake=lakes.emplace_back();
            int n;
            if (!(in>>lake.id>>lake.center.x>>lake.center.y>>lake.depth>>lake.water>>n) ||
                n<3 || n>512 || lake.depth<.3f || lake.depth>20 ||
                lake.water< -3 || lake.water>-.25f) return false;
            lake.rim.reserve(n);
            for (int i=0;i<n;++i)
            {
                Point p{};
                if (!(in>>p.x>>p.y) || std::abs(p.x)>2500 || std::abs(p.y)>2500) return false;
                float dx=p.x-lake.center.x,dy=p.y-lake.center.y;
                float len=std::hypot(dx,dy);
                if (len<1.f) return false;
                p.x+=dx*radius/len; p.y+=dy*radius/len;
                lake.minX=std::min(lake.minX,p.x); lake.maxX=std::max(lake.maxX,p.x);
                lake.minY=std::min(lake.minY,p.y); lake.maxY=std::max(lake.maxY,p.y);
                lake.rim.push_back(p);
            }
        }
        return true;
    }
    bool readRivers(std::istream& in,bool profiles)
    {
        int count;
        if (!(in>>count) || count<0 || count>8) return false;
        for (int j=0;j<count;++j)
        {
            auto& r=rivers.emplace_back();
            int n,m;
            if (!(in>>r.id>>r.width>>r.depth>>r.water>>r.margin>>r.bank>>n>>m) ||
                n<2 || n>6000 || m<0 || m>1024 || r.width<2 || r.width>45 ||
                r.depth<.3f || r.depth>12 || r.water>-.25f || r.water< -3 ||
                r.margin<.4f || r.margin>6 || (r.bank!="natural" && r.bank!="stone")) return false;
            Point right{},left{};
            for (int i=0;i<n;++i)
            {
                float u,v,nx,ny;
                if (!(in>>u>>v>>nx>>ny) || std::abs(u)>2600 || std::abs(v)>2600 ||
                    std::abs(nx*nx+ny*ny-1)>.001f) return false;
                float width=r.width,depth=r.depth;
                if (profiles && (!(in>>width>>depth) || width<2 || width>45 || depth<.3f || depth>12))
                    return false;
                const float edge=width*.5f+r.margin+radius;
                Point a0{u-edge*nx,v-edge*ny},a1{u+edge*nx,v+edge*ny};
                if (i)
                {
                    Strip q{right,a0,a1,left};
                    int x0=cell(u),x1=x0,y0=cell(v),y1=y0;
                    for (auto p:q)
                    {
                        x0=std::min(x0,cell(p.x)); x1=std::max(x1,cell(p.x));
                        y0=std::min(y0,cell(p.y)); y1=std::max(y1,cell(p.y));
                    }
                    for (int col=x0;col<=x1;++col)
                        for (int row=y0;row<=y1;++row)
                            riverGrid[{col,row}].push_back(q);
                }
                right=a0; left=a1;
            }
            for (int k=0;k<m;++k)
            {
                auto& d=r.bridges.emplace_back();
                if (!(in>>d.axis>>d.along>>d.across>>d.span>>d.breadth) ||
                    (d.axis!=0 && d.axis!=1) || d.span<=0 || d.breadth<=0) return false;
            }
        }
        return true;
    }
    struct WallEdge {Point a,b;};
    std::map<std::pair<int,int>,std::vector<WallEdge>> wallGrid;
    std::map<std::pair<int,int>,std::vector<Strip>> deckGrid;
    bool readLayout(std::istream& in)
    {
        std::string stamp;
        int walls,decks;
        if (!(in>>stamp>>walls>>decks) || walls<0 || walls>50000 || decks<0 || decks>20000) return false;
        for (int i=0;i<walls+decks;++i)
        {
            Strip q{};
            const bool wall=i<walls;
            const float margin=wall ? radius+.11f : .0f;
            int x0=999,y0=999,x1=-999,y1=-999;
            for (int j=0;j<(wall ? 2 : 4);++j)
            {
                Point& p=q[j];
                if (!(in>>p.x>>p.y) || std::abs(p.x)>2510 || std::abs(p.y)>2510) return false;
                x0=std::min(x0,cell(p.x-margin)); x1=std::max(x1,cell(p.x+margin));
                y0=std::min(y0,cell(p.y-margin)); y1=std::max(y1,cell(p.y+margin));
            }
            for (int col=x0;col<=x1;++col)
                for (int row=y0;row<=y1;++row)
                {
                    if (wall)
                    {
                        // Skip empty cells in the bounding box of a long diagonal.
                        if (distanceSquared(col*3+1.5f,row*3+1.5f,q[0],q[1])<6.25f)
                            wallGrid[{col,row}].push_back({q[0],q[1]});
                    }
                    else deckGrid[{col,row}].push_back(q);
                }
        }
        return true;
    }
    static float distanceSquared(float u,float v,Point a0,Point a1)
    {
        const float du=a1.x-a0.x,dv=a1.y-a0.y;
        const float t=std::clamp(((u-a0.x)*du+(v-a0.y)*dv)/std::max(.000001f,du*du+dv*dv),0.f,1.f);
        const float dx=u-a0.x-t*du,dy=v-a0.y-t*dv;
        return dx*dx+dy*dy;
    }
    bool inChannel(float u,float v) const
    {
        for (const auto& lake:lakes) if (lake.contains(u,v)) return true;
        return onStrip(riverGrid,u,v);
    }
    static bool onStrip(const std::map<std::pair<int,int>,std::vector<Strip>>& strips,float u,float v)
    {
        auto it=strips.find({cell(u),cell(v)});
        if (it==strips.end()) return false;
        for (const auto& q:it->second)
        {
            bool inside=true;
            Point last=q.back();
            for (auto p:q)
            {
                if ((p.x-last.x)*(v-last.y)-(p.y-last.y)*(u-last.x)<-.0001f)
                { inside=false; break; }
                last=p;
            }
            if (inside) return true;
        }
        return false;
    }
    bool load(std::istream &in)
    {
        std::string magic;
        int count=0;
        multi=(in >> std::ws).peek()=='C';
        if (multi && (!(in >> magic >> count >> spawnX >> spawnY >> spawnYaw)
            || (magic!="CAMPUS1" && magic!="CAMPUS2" && magic!="CAMPUS3" && magic!="CAMPUS4" && magic!="CAMPUS5") || count<(magic=="CAMPUS5"?0:1) || count>64))
            return false;
        const bool profiles=magic=="CAMPUS4" || magic=="CAMPUS5";
        streaming=magic=="CAMPUS2" || magic=="CAMPUS3" || profiles;
        if (streaming && (!(in >> loadDistance >> unloadDistance) || loadDistance<12 ||
            unloadDistance<loadDistance+5 || unloadDistance>130)) return false;
        rivers.clear(); riverGrid.clear(); lakes.clear();
        if ((magic=="CAMPUS3" || profiles) && !readRivers(in,profiles)) return false;
        if (profiles && !readLakes(in)) return false;
        wallGrid.clear(); deckGrid.clear();
        if (magic=="CAMPUS5" && !readLayout(in)) return false;
        turf=false; limitX=178; limitY=168;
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
                    (p.type!="teaching" && p.type!="dorm") || std::abs(p.x)>2500 ||
                    std::abs(p.y)>2500 || p.z<0 || p.z>3 || std::abs(p.angle)>360)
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
                o.color.size() != 6 || o.w <= 0 || o.d <= 0 || o.h <= 0 || o.w > (yard ? 5000 : 500) || o.d > (yard ? 5000 : 500) ||
                std::abs(o.x) > (yard ? 2550 : 500) || std::abs(o.y) > (yard ? 2550 : 500))
                return false;
            // A single full-site lawn does not need a grid entry for every 3 m cell.
            if (yard && i==0 && o.kind==1 && o.material==8 && o.x==0 && o.y==0)
            {
                limitX=o.w*.5f-2; limitY=o.d*.5f-2;
                turfZ=o.z+o.h*.5f; turf=true;
                continue;
            }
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
        pitch = rivers.empty() && lakes.empty() ? .15f : -.095f;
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
        if (std::abs(px) > (multi ? limitX : 88) || std::abs(py) > (multi ? limitY : 79))
            return false;
        const auto walls=wallGrid.find({cell(px),cell(py)});
        if (walls!=wallGrid.end())
            for (const auto& w:walls->second)
                if (distanceSquared(px,py,w.a,w.b)<(radius+.11f)*(radius+.11f)) return false;
        auto it = grid.find({cell(px), cell(py)});
        float ground = z - .30f;
        if (turf && turfZ<=z+.221f && (!inChannel(px,py) || onStrip(deckGrid,px,py))) ground=std::max(ground,turfZ);
        if (it != grid.end()) for (int index : it->second)
        {
            auto &o = boxes[index];
            if (o.open || !overlaps(o, px, py))
                continue;
            // Only the continuous turf is cut out. Paved bridge decks still support walking.
            if (!o.site && o.material==8 && inChannel(px,py)) continue;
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
