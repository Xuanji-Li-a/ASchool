#include "../Source/ASchool/Walk.h"
#include <fstream>
#include <iostream>
#include <cstdlib>
#include <queue>
using namespace campus;
static World world;
static int attempted = 0;
static void require(bool ok, const char *what)
{
    if (!ok)
    {
        std::cerr << what << " failed near " << world.x << " " << world.y << " " << world.z << "\n";
        std::exit(1);
    }
}
static void go(float x, float y)
{
    float u = world.x, v = world.y;
    int n = int(std::hypot(x - u, y - v) / .035f) + 1;
    for (int i = 1; i <= n; ++i)
        require(world.moveTo(u + (x - u) * i / n, v + (y - v) * i / n), "walk");
    world.eye = world.z + 1.62f;
}
static void stairs(int side, bool up)
{
    float outer = side * (world.a + 3.15f), inner = side * (world.a + 1.05f);
    go(side * (world.a - .76f), 0);
    go(side * (world.a - .76f), -1.55f);
    go(up ? outer : inner, -1.55f);
    go(up ? outer : inner, 3);
    go(up ? inner : outer, 3);
    go(up ? inner : outer, -1.55f);
    go(side * (world.a - .76f), -1.55f);
    go(side * (world.a - .76f), 0);
    go(0, 0);
}
// Explore each storey with the real collision controller. An open floor need
// not have a straight centreline or a fixed number of rooms on each side.
static void checkPlan()
{
    constexpr int scale=10;
    const int mx=int((world.a-.28f)*scale), my=int((world.b-.28f)*scale);
    const int stride=mx*2+1;
    auto index=[=](int x,int y){return (y+my)*stride+x+mx;};
    for (int level=0;level<world.floors;level++)
    {
        float floor=level*world.height;
        world.z=floor;
        world.eye=floor+1.62f;
        std::vector<bool> seen(stride*(2*my+1));
        std::queue<std::pair<int,int>> pending;
        auto visit=[&](int x,int y){
            if (std::abs(x)>mx || std::abs(y)>my || seen[index(x,y)]) return;
            world.z=floor;
            if (!world.moveTo(x*.1f,y*.1f) || std::abs(world.z-floor)>.01f) return;
            seen[index(x,y)]=true;
            pending.emplace(x,y);
        };
        visit(-mx,-16);
        while (!pending.empty())
        {
            auto [x,y]=pending.front();
            pending.pop();
            visit(x-1,y); visit(x+1,y); visit(x,y-1); visit(x,y+1);
        }
        require(seen[index(mx,-16)], "connect both stairs");
        if (!level)
            require(seen[index(0,-my)] && seen[index(0,my)], "lobby entrances");
        for (auto &r: world.rooms)
        {
            if (std::abs(r.z-floor)>.01f) continue;
            bool vertical=std::abs(std::abs(r.doorX-r.x)-r.width/2)<.01f;
            float dx=vertical ? (r.x>r.doorX ? 1.f:-1.f):0;
            float dy=vertical ? 0:(r.y>r.doorY ? 1.f:-1.f);
            float x=r.doorX-dx*.65f, y=r.doorY-dy*.65f;
            int i=int(std::round(x*scale)), j=int(std::round(y*scale));
            require(std::abs(i)<=mx && std::abs(j)<=my && seen[index(i,j)],"corridor to door");
            world.z=floor;
            require(world.moveTo(x,y),"door approach");
            world.yaw=std::atan2(dx,dy);
            int door=world.target();
            require(door>=0 && world.boxes[door].tag==std::to_string(r.number),"target by id");
            require(!world.moveTo(r.doorX,r.doorY),"closed door");
            require(world.toggle(door),"open");
            go(r.doorX,r.doorY);
            require(!world.toggle(door),"blocked closure");
            go(r.doorX+dx*.65f,r.doorY+dy*.65f);
            require(world.roomAt(world.x,world.y,world.z)==&r,"room bounds");
            go(x,y);
            require(world.toggle(door),"close");
            attempted++;
        }
    }
    // Walk both flights from the landings without assuming where the hall runs.
    for (int side : {-1,1})
    {
        world.z=0;
        require(world.moveTo(side*mx*.1f,-1.55f),"landing");
        for (bool up : {true,false})
            for (int i=1;i<world.floors;i++)
            {
                float outer=side*(world.a+3.15f), inner=side*(world.a+1.05f);
                go(up?outer:inner,-1.55f);
                go(up?outer:inner,3);
                go(up?inner:outer,3);
                go(up?inner:outer,-1.55f);
                go(side*mx*.1f,-1.55f);
                require(std::abs(world.z-(up?i:world.floors-1-i)*world.height)<.01f,"stairs");
            }
    }
    require(attempted==int(world.rooms.size()),"room count");
    std::cout<<"PASS: both staircases, both entrances and "<<attempted<<" planned door visits\n";
}
static void checkCampus()
{
    require(world.sites.size()>1 || !world.wallGrid.empty(),"campus sites");
    require(world.moveTo(world.x,world.y),"initial spawn");
    int crossed=0;
    for (const auto& river:world.rivers)
        for (const auto& d:river.bridges)
        {
            auto pt=[&](float u,float v){
                u+=d.along; v+=d.across;
                return d.axis ? Point{v,u} : Point{u,v};
            };
            Point start=pt(-d.span/2-.2f,0),end=pt(d.span/2+.2f,0),middle=pt(0,0);
            world.z=0;
            require(world.moveTo(start.x,start.y),"bridge approach");
            go(end.x,end.y);
            go(middle.x,middle.y);
            require(world.inChannel(middle.x,middle.y),"water under deck");
            for (int side:{-1,1})
            {
                auto rail=pt(0,side*(d.breadth/2-.11f));
                require(!world.moveTo(rail.x,rail.y),"guardrail");
                auto water=pt(0,side*(d.breadth/2+1.f));
                if (world.inChannel(water.x,water.y))
                    require(!world.moveTo(water.x,water.y),"no walking on water");
            }
            ++crossed;
        }
    std::cout << world.rivers.size() << " rivers, " << crossed << " bridge crossings OK\n";
    world.reset();
    if (world.sites.size()>=3 && world.sites[1].id=="A1" && world.sites[2].id=="D1"
        && world.sites[1].x==-8 && world.sites[1].y==16 && world.sites[2].x==33
        && world.sites[2].y==-12 && world.sites[2].angle==90 && world.sites[1].angle==0
        && world.x==-8 && world.y==-38)
    {
        go(-8,16);
        require(std::abs(world.z-world.sites[1].z)<.01f,"school entrance");
        go(-8,-12);
        go(33,-12);
        require(std::abs(world.z-world.sites[2].z)<.01f,"raised dorm entrance");
        go(-8,-12);
        world.reset();
        require(world.x==-8 && world.y==-38,"outdoor reset");
    }
    for (int site=1;site<int(world.sites.size());++site)
    {
        const auto& p=world.sites[site];
        if (world.streaming)
        {
            require(world.coverage(0.f)==0.f && world.coverage(world.loadDistance)==1.f &&
                    std::abs(world.coverage(.825f*world.loadDistance)-.5f)<.001f,"smooth window fade");
            for (float distance : {world.loadDistance-1,world.loadDistance+2,world.unloadDistance+1})
            {
                world.x=p.gx(0,-p.b-distance);
                world.y=p.gy(0,-p.b-distance);
                require(world.wantsDetail(site,false)==(distance<world.loadDistance),"load threshold");
                require(world.wantsDetail(site,true)==(distance<world.unloadDistance),"unload threshold");
            }
        }
        auto local=[&](float x,float y){go(p.gx(x,y),p.gy(x,y));};
        auto start=[&](float x,float y,float z){
            world.z=p.z+z;
            world.eye=world.z+1.62f;
            require(world.moveTo(p.gx(x,y),p.gy(x,y)),"local start");
        };
        for (auto &r:world.rooms)
        {
            if (r.site!=site) continue;
            bool vertical=std::abs(std::abs(r.doorX-r.x)-r.width/2)<.01f;
            float dx=vertical ? (r.x>r.doorX ? 1.f:-1.f):0;
            float dy=vertical ? 0:(r.y>r.doorY ? 1.f:-1.f);
            float x=r.doorX-dx*.8f, y=r.doorY-dy*.8f;
            start(x,y,r.z);
            world.yaw=std::atan2(dx,dy)+p.angle*.01745329252f;
            int door=world.target();
            require(door>=0 && world.boxes[door].site==site &&
                    world.boxes[door].tag==std::to_string(r.number),"campus door id");
            require(!world.moveTo(p.gx(r.doorX,r.doorY),p.gy(r.doorX,r.doorY)),"campus closed");
            require(world.toggle(door),"open door");
            local(r.doorX,r.doorY);
            require(!world.toggle(door),"block closure");
            local(r.doorX+dx*.8f,r.doorY+dy*.8f);
            require(world.roomAt(p.lx(world.x,world.y),p.ly(world.x,world.y),world.z-p.z,site)==&r,"room identity");
            if (p.type=="dorm")
            {
                local(r.doorX,r.doorY+dy*1.34f);
                local(r.x,r.doorY+dy*1.34f);
                local(r.x,dy*(p.b-.75f));
                int pane=world.target();
                require(pane>=0 && world.boxes[pane].site==site && world.boxes[pane].kind==3 &&
                        world.toggle(pane) && world.toggle(pane),"dorm window");
                local(r.x,r.doorY+dy*1.34f);
                local(r.doorX,r.doorY+dy*1.34f);
            }
            local(x,y);
            require(world.toggle(door),"close door");
            ++attempted;
        }
        for (int side:{-1,1})
        {
            float end=side*(p.a-.76f),outer=side*(p.a+3.15f), inner=side*(p.a+1.05f);
            start(end,-1.55f,0);
            for (bool up:{true,false})
                for (int i=1;i<p.floors;++i)
                {
                    local(up?outer:inner,-1.55f);
                    local(up?outer:inner,3);
                    local(up?inner:outer,3);
                    local(up?inner:outer,-1.55f);
                    local(end,-1.55f);
                    require(std::abs(world.z-p.z-(up?i:p.floors-1-i)*p.height)<.01f,"campus stairs");
                }
        }
    }
    require(attempted==int(world.rooms.size()),"all campus rooms");
    std::cout<<"PASS: "<<world.sites.size()-1<<" buildings, "<<attempted<<" rooms, dorm windows and stairs\n";
}
int main(int argc, char **argv)
{
    std::ifstream file(argc > 1 ? argv[1] : "Content/Generated/teaching_01.scene");
    require(world.load(file), "load");
    if (argc==3 && std::string(argv[2])=="--environment-fixture")
    {
        // Template-independent walking test from Tools/test_environment.py.
        int poles=0,trees=0;
        for (const auto& box : world.boxes)
        {
            if (box.tag!="pole" && box.tag!="avenue") continue;
            require(!world.moveTo(box.x,box.y),"street obstacle");
            if (box.tag=="pole") ++poles;
            else ++trees;
        }
        require(poles>0 && trees>0,"roadside objects");
        world.reset();
        go(50,0);
        go(-50,0);
        std::cout<<"PASS: streetlight and tree collision, parking aisle and plaza crossing\n";
        return 0;
    }
    if (argc==3 && std::string(argv[2])=="--street-fixture")
    {
        // Deterministic outline-only scene from Tools/test_streets.py.
        require(world.sites.size()==1 && world.multi,"no template buildings");
        go(13,10);
        require(!world.moveTo(0,15),"river bank");
        require(!world.moveTo(-1.22f,1.59f),"slanted guardrail");
        go(13,-6);
        go(20,-6);
        go(20,0);
        require(!world.moveTo(25,0),"outer wall");
        require(!world.moveTo(19,5),"recess wall");
        go(17,0);
        go(17,6);
        std::cout<<"PASS: angled bridge, rails, open entrance and concave lobby\n";
        return 0;
    }
    if (world.multi)
    {
        checkCampus();
        return 0;
    }
    if (world.planned)
    {
        checkPlan();
        return 0;
    }
    require(int(world.rooms.size()) % world.floors == 0, "rooms");
    for (int i = 0; i < 720; i++)
        world.walk(1, 0, 5.f / 60, 1.f / 60);
    require(world.y > world.b + 1 && std::abs(world.x) < .001f, "forward through lobby");
    world.walk(0, 1, .5f, 1.f / 60);
    require(world.x > .49f, "strafe right");
    world.reset();
    go(0, 0);
    for (int side : {-1, 1})
    {
        for (int i = 0; i < world.floors; i++)
        {
            if (i)
                stairs(side, true);
            require(std::abs(world.z - i * world.height) < .01f, "floor");
            for (auto r : world.rooms)
            {
                if (std::abs(r.z - world.z) > .01f)
                    continue;
                float s = r.y > 0 ? 1.f : -1.f;
                go(r.doorX, 0);
                go(r.doorX, r.doorY - s);
                world.yaw = s > 0 ? 0 : 3.141593f;
                int k = world.target();
                require(k >= 0 && world.boxes[k].tag == std::to_string(r.number), "door target");
                require(!world.moveTo(r.doorX, r.doorY), "closed collision");
                require(world.toggle(k), "open");
                go(r.doorX, r.doorY);
                require(!world.toggle(k), "blocked closure");
                go(r.doorX, s * (world.b - .72f));
                go(r.x, s * (world.b - .72f));
                int pane = world.target();
                require(pane >= 0 && world.boxes[pane].kind == 3 && world.toggle(pane), "window");
                require(!world.moveTo(r.x, s * world.b), "sill");
                require(world.toggle(pane), "close window");
                go(r.doorX, s * (world.b - .72f));
                go(r.doorX, r.doorY - s);
                require(world.toggle(k), "close");
                go(r.doorX, 0);
                attempted++;
            }
            go(0, 0);
        }
        for (int i = world.floors - 1; i > 0; i--)
            stairs(side, false);
        require(std::abs(world.z) < .01f, "return");
    }
    go(0, world.b + 3);
    require(attempted == 2 * int(world.rooms.size()), "all rooms");
    std::cout << "PASS: two entrances, both staircases up/down, " << attempted
              << " room visits, door and window checks\n";
}
