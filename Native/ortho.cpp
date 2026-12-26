// Orthographic XY rasterizer for the Jiading reference. No GPU or Blender render context.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <vector>
using namespace std;
struct Point {float x,y,z;};
struct RGBA {uint8_t r,g,b,kind;};
struct Face {Point p[3]; RGBA color;};
static_assert(sizeof(Face)==40);
constexpr int W=8000,H=9600;
int main(){
    ifstream src("ortho.bin",ios::binary);
    if(!src) return 1;
    vector<float> z(W*H,-1e9f);
    vector<RGBA> pixels(W*H,{231,236,223,0});
    vector<uint8_t> layers(W*H);
    vector<Face> batch(32768);
    while(src){
        src.read(reinterpret_cast<char*>(batch.data()),batch.size()*sizeof(Face));
        if(src.gcount()%sizeof(Face)) return 2;
        for(int i=0;i<int(src.gcount()/sizeof(Face));++i){
            auto f=batch[i];
            for(auto& p:f.p){p.x=W*.5f+4*p.x-.5f;p.y=H*.5f-4*p.y-.5f;}
            auto [a,b,c]=f.p;
            int l=max(0,int(ceil(min({a.x,b.x,c.x})))),r=min(W-1,int(floor(max({a.x,b.x,c.x}))));
            int t=max(0,int(ceil(min({a.y,b.y,c.y})))),d=min(H-1,int(floor(max({a.y,b.y,c.y}))));
            if(l>r||t>d)continue;
            float det=(b.x-a.x)*(c.y-a.y)-(c.x-a.x)*(b.y-a.y);
            if(abs(det)<1.e-5f)continue;
            float ux=(c.y-a.y)/det,uy=(a.x-c.x)/det,vx=(a.y-b.y)/det,vy=(b.x-a.x)/det;
            int kind=f.color.kind;
            // Separate semantic masks keep rooftops, pavement and tree crowns independently visible.
            if(kind==3 && !(f.color.b>f.color.r+8 && f.color.b>=f.color.g-25)) kind=0;
            for(int y=t;y<=d;y++){
                float sy=(y-a.y)*uy,ty=(y-a.y)*vy;
                for(int x=l;x<=r;x++){
                    float u=(x-a.x)*ux+sy,v=(x-a.x)*vx+ty;
                    if(u<-.000001f||v<-.000001f||u+v>1.000001f)continue;
                    int k=y*W+x;
                    if(kind) layers[k]|=uint8_t(1<<(kind-1));
                    float h=a.z+u*(b.z-a.z)+v*(c.z-a.z);
                    if(h>=z[k]){z[k]=h;pixels[k]=f.color;}
                }
            }
        }
    }
    ofstream out("ortho.rgba",ios::binary);
    out.write(reinterpret_cast<char*>(pixels.data()),pixels.size()*4);
    out.write(reinterpret_cast<char*>(layers.data()),layers.size());
    return out ? 0:3;
}
