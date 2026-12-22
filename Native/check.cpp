#include "../Source/ASchool/Walk.h"
#include <fstream>
#include <iostream>
#include <cstdlib>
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
int main(int argc, char **argv)
{
    std::ifstream file(argc > 1 ? argv[1] : "Content/Generated/teaching_01.scene");
    require(world.load(file), "load");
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
