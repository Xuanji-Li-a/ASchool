static const char* shader = R"shader(
cbuffer View : register(b0) {
 row_major float4x4 vp, lightVP;
 float4 camera, look, side, up, info;
}
Texture2D<float> depthMap : register(t0);
Texture2D<float4> labels : register(t1);
SamplerState linearSampler:register(s0);
SamplerComparisonState cmp:register(s1);
struct V {float3 p:POSITION; float3 n:NORMAL; float3 color:COLOR; float2 uv:TEXCOORD; float m:TEXCOORD1;};
struct P {float4 p:SV_POSITION; float3 pos:TEXCOORD0;float3 n:NORMAL;float3 col:COLOR;float2 uv:TEXCOORD1;float m:TEXCOORD2;};
P vs(V v){
 P o; o.p=mul(float4(v.p,1),vp);
 o.pos=v.p;o.col=v.color;o.n=v.n;o.uv=v.uv;o.m=v.m;return o;
}
float4 shadow(V v):SV_POSITION{return mul(float4(v.p,1),lightVP);}
float hash(float2 p) {return frac(52.982*frac(dot(p,float2(.06711,.005837))));}
float noise(float2 p){
 float2 i=floor(p), f=frac(p);f=f*f*(3-2*f);
 return lerp(lerp(hash(i),hash(i+float2(1,0)),f.x),lerp(hash(i+float2(0,1)),hash(i+1),f.x),f.y);
}
float3 sun=normalize(float3(-.55,-.76,.91));
float3 sky(float3 d){
 float horizon=pow(1-saturate(d.z),3);
 float3 c=lerp(float3(.19,.49,.78),float3(.91,.91,.84),horizon);
 float2 uv=d.xy/max(.05,d.z)*1.9;
 float clouds=noise(uv)*.65+noise(uv*2.5)*.25+noise(uv*6)*.1;
 c=lerp(c,float3(1,.995,.96),smoothstep(.52,.79,clouds)*.65*saturate(d.z*6));
 return c+pow(saturate(dot(d,sun)),30)*.24;
}
float visibility(float3 p,float3 n){
 float4 sp=mul(float4(p+n*.026,1),lightVP);
 float2 uv=sp.xy*float2(.5,-.5)+.5;
 if(any(uv<.001)||any(uv>.999))return 1;
 float a=0;
 [unroll] for(int i=-1;i<=1;i++) [unroll] for(int j=-1;j<=1;j++)
 a+=depthMap.SampleCmpLevelZero(cmp,uv+float2(i,j)/2048,sp.z-.00028);
 return a/9;
}
float4 ps(P v):SV_TARGET{
 float3 p=v.pos,n=normalize(v.n),d=normalize(p-camera.xyz);
 float3 col=v.col;
 float2 uv=abs(n.z)>.6?p.xy:float2(abs(n.y)>.6?p.x:p.y,p.z);
 float m=round(v.m);
 float grain=hash(floor(uv*180))-.5;
 if(m==10) {
    float text=labels.Sample(linearSampler,v.uv).r;
    return float4(lerp(col,float3(1,.94,.76),text),1);
 }
 if(m==7)return float4(1,.987,.87,1);
 if(m==6) {
    float3 refl=reflect(d,n);
    float3 glass=lerp(float3(.10,.21,.24),sky(refl),saturate(.24+refl.z*.78));
    return float4(glass+noise(p.xz*8)*.023,.49+.37*pow(1-abs(dot(d,n)),3));
 }
 if(m==1 || m==2 || m==3) {
    float2 q=uv*(m==2?float2(2.85,7.4):m==1?float2(.88,1.64):float2(1.25,1.25));
    if(m!=3)q.x+=.5*(floor(q.y)%2);
    float2 edge=min(frac(q),1-frac(q));
    float2 aa=max(fwidth(q),.0001);
    float2 grooves=1-smoothstep(float2(0,0),aa+(m==2?.055:.016),edge);
    float grout=max(grooves.x,grooves.y)*saturate(1-max(aa.x,aa.y));
    col*=.95+.095*hash(floor(q));
    col=lerp(col,m==2?float3(.81,.72,.62):col*.65,grout*.74);
 }
 if(m==4)col*=.88+.19*noise(uv*float2(4,115));
 if(m==8)col*=.82+.24*noise(uv*.9)+.22*grain;
 if(m==5)col*=.8+.31*noise(uv*4)+.13*grain;
 col*=.971+.044*noise(uv*1.7)+.043*grain;
 float inside=saturate(min(info.x-abs(p.x),info.y-abs(p.y))*2)*step(p.z,info.z-.16);
 float light=saturate(dot(n,sun))*visibility(p,n);
 float3 ambient=float3(.67,.74,.825)+n.z*.099;
 ambient=lerp(ambient,float3(.85,.85,.81)+n.z*.037,inside);
 col*=ambient+float3(.58,.50,.39)*light;
 float floorZ=frac(max(p.z,0)/info.w)*info.w;
 if(inside>.5 && abs(n.z)<.5)col*=.72+.28*smoothstep(0,.75,min(floorZ,info.w-floorZ));
 if(inside>.5 && n.z<-.8 && m==3)col=lerp(col,float3(.82,.81,.76),.8);
 if(m==3 && n.z>.6)col*=.94+.06*cos(uv.x*1.6);
 if(inside>.5 && n.z>.6 && m==3)col+=.08*pow(saturate(dot(reflect(d,n),sun)),6);
 float fog=1-exp(-.0021*length(camera.xyz-p));
 return float4(lerp(col,float3(.8,.875,.93),fog),1);
}
struct Screen {float4 p:SV_POSITION;float2 uv:TEXCOORD;};
Screen screen(uint i:SV_VertexID){
 Screen o;o.uv=float2((i<<1)&2,i&2);o.p=float4(o.uv*float2(2,-2)+float2(-1,1),1,1);return o;
}
float4 background(Screen v):SV_TARGET{
 float2 xy=(v.uv-.5)*float2(2,-2);
 return float4(sky(normalize(look.xyz+side.xyz*xy.x+up.xyz*xy.y)),1);
}
float4 hud(Screen v):SV_TARGET{
 float4 c=labels.Sample(linearSampler,v.uv);
 if(all(c.rgb<.002))discard;
 return float4(c.rgb,c.g>.40?1:.85);
}
)shader";
