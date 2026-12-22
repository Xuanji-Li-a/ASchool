#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <filesystem>
#include <chrono>
#include <stdexcept>
#include <fstream>
#include <iostream>
#include "geometry.h"
#include "shader.h"
using Microsoft::WRL::ComPtr;
namespace fs = std::filesystem;
static World world;
static int width = 1280, height = 720;
static bool active = false, captured = false, dirty = false, help = true;
static void check(HRESULT hr)
{
    if (FAILED(hr))
        throw std::runtime_error("Direct3D HRESULT " + std::to_string(hr));
}
struct Canvas
{
    int w, h;
    void *pixels = nullptr;
    HDC dc = CreateCompatibleDC(nullptr);
    HBITMAP bmp;
    HGDIOBJ old;
    Canvas(int x, int y) : w(x), h(y)
    {
        BITMAPINFO info = {};
        auto &bi = info.bmiHeader;
        bi.biSize = sizeof(bi);
        bi.biWidth = w;
        bi.biHeight = -h;
        bi.biPlanes = 1;
        bi.biBitCount = 32;
        bmp = CreateDIBSection(dc, &info, DIB_RGB_COLORS, &pixels, nullptr, 0);
        if (!bmp)
            throw std::runtime_error("Canvas initialization failed");
        old = SelectObject(dc, bmp);
        SetBkMode(dc, TRANSPARENT);
        clear();
    }
    void clear()
    {
        GdiFlush();
        memset(pixels, 0, w * h * 4);
    }
    ~Canvas()
    {
        SelectObject(dc, old);
        DeleteObject(bmp);
        DeleteDC(dc);
    }
    void rect(int x, int y, int a, int b, COLORREF color = RGB(15, 36, 41))
    {
        RECT r{x, y, x + a, y + b};
        HBRUSH brush = CreateSolidBrush(color);
        FillRect(dc, &r, brush);
        DeleteObject(brush);
    }
    void text(std::wstring s, int x, int y, int a, int b, int size, COLORREF color = RGB(255, 255, 255),
              bool center = true)
    {
        HFONT font = CreateFontW(-size, 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, DEFAULT_CHARSET, 0, 0,
                                 ANTIALIASED_QUALITY, 0, L"Microsoft YaHei UI");
        auto prev = SelectObject(dc, font);
        SetTextColor(dc, color);
        RECT r{x, y, x + a, y + b};
        DrawTextW(dc, s.c_str(), -1, &r,
                  DT_SINGLELINE | DT_VCENTER | DT_NOPREFIX | (center ? DT_CENTER : DT_LEFT));
        SelectObject(dc, prev);
        DeleteObject(font);
    }
};
static std::wstring utf8(const std::string &s)
{
    std::wstring out(s.size(), 0);
    int n = MultiByteToWideChar(CP_UTF8, 0, s.c_str(), int(s.size()), out.data(), int(out.size()));
    out.resize(n);
    return out;
}
struct View
{
    XMMATRIX vp, lightVP;
    XMVECTOR camera, look, side, up, info;
};
struct Renderer
{
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<IDXGISwapChain> swap;
    ComPtr<ID3D11Texture2D> color;
    ComPtr<ID3D11RenderTargetView> rt;
    ComPtr<ID3D11DepthStencilView> depth, shadow;
    ComPtr<ID3D11ShaderResourceView> depthSRV, labels, hud;
    ComPtr<ID3D11VertexShader> vs, vsShadow, screen;
    ComPtr<ID3D11PixelShader> ps, psSky, psHUD;
    ComPtr<ID3D11InputLayout> layout;
    ComPtr<ID3D11Buffer> vertices, cb;
    ComPtr<ID3D11RasterizerState> raster;
    ComPtr<ID3D11BlendState> blend;
    ComPtr<ID3D11SamplerState> linear, cmp;
    Mesh mesh;
    Canvas overlay{width, height};
    std::wstring last;
    bool recast = true;
    ComPtr<ID3DBlob> compile(const char *entry, const char *profile)
    {
        ComPtr<ID3DBlob> blob, errors;
        auto result = D3DCompile(shader, strlen(shader), nullptr, nullptr, nullptr, entry, profile, 0, 0,
                                 &blob, &errors);
        if (FAILED(result) && errors)
            throw std::runtime_error((char *)errors->GetBufferPointer());
        check(result);
        return blob;
    }
    void makeVS(const char *entry, ID3D11VertexShader **out, bool withLayout = false)
    {
        auto b = compile(entry, "vs_5_0");
        check(dev->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, out));
        if (withLayout)
        {
            D3D11_INPUT_ELEMENT_DESC fields[] = {{"POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 0},
                                                 {"NORMAL", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 12},
                                                 {"COLOR", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 24},
                                                 {"TEXCOORD", 0, DXGI_FORMAT_R32G32_FLOAT, 0, 36},
                                                 {"TEXCOORD", 1, DXGI_FORMAT_R32_FLOAT, 0, 44}};
            check(dev->CreateInputLayout(fields, 5, b->GetBufferPointer(), b->GetBufferSize(), &layout));
        }
    }
    void makePS(const char *entry, ID3D11PixelShader **out)
    {
        auto b = compile(entry, "ps_5_0");
        check(dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, out));
    }
    ComPtr<ID3D11Texture2D> tex(int w, int h, DXGI_FORMAT format, UINT flags, void *data = nullptr)
    {
        D3D11_TEXTURE2D_DESC t = {};
        t.Width = w;
        t.Height = h;
        t.MipLevels = t.ArraySize = t.SampleDesc.Count = 1;
        t.Format = format;
        t.BindFlags = flags;
        ComPtr<ID3D11Texture2D> result;
        D3D11_SUBRESOURCE_DATA initial{data, UINT(w * 4), 0};
        check(dev->CreateTexture2D(&t, data ? &initial : nullptr, &result));
        return result;
    }
    void upload(Canvas &c, ComPtr<ID3D11ShaderResourceView> &dest)
    {
        GdiFlush();
        auto t = tex(c.w, c.h, DXGI_FORMAT_B8G8R8A8_UNORM, D3D11_BIND_SHADER_RESOURCE, c.pixels);
        check(dev->CreateShaderResourceView(t.Get(), nullptr, dest.ReleaseAndGetAddressOf()));
    }
    void init(HWND window)
    {
        DXGI_SWAP_CHAIN_DESC sc = {};
        sc.BufferDesc.Width = width;
        sc.BufferDesc.Height = height;
        sc.BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        sc.SampleDesc.Count = 1;
        sc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
        sc.BufferCount = 2;
        sc.OutputWindow = window;
        sc.Windowed = TRUE;
        sc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        if (window)
        {
            check(D3D11CreateDeviceAndSwapChain(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, 0, nullptr, 0,
                                                D3D11_SDK_VERSION, &sc, &swap, &dev, nullptr, &ctx));
            check(swap->GetBuffer(0, IID_PPV_ARGS(color.GetAddressOf())));
        }
        else
        {
            check(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_WARP, nullptr, 0, nullptr, 0, D3D11_SDK_VERSION,
                                    &dev, nullptr, &ctx));
            color = tex(width, height, sc.BufferDesc.Format, D3D11_BIND_RENDER_TARGET);
        }
        check(dev->CreateRenderTargetView(color.Get(), nullptr, &rt));
        auto z = tex(width, height, DXGI_FORMAT_D32_FLOAT, D3D11_BIND_DEPTH_STENCIL);
        check(dev->CreateDepthStencilView(z.Get(), nullptr, &depth));
        auto s =
            tex(2048, 2048, DXGI_FORMAT_R32_TYPELESS, D3D11_BIND_DEPTH_STENCIL | D3D11_BIND_SHADER_RESOURCE);
        D3D11_DEPTH_STENCIL_VIEW_DESC dv = {DXGI_FORMAT_D32_FLOAT, D3D11_DSV_DIMENSION_TEXTURE2D};
        check(dev->CreateDepthStencilView(s.Get(), &dv, &shadow));
        D3D11_SHADER_RESOURCE_VIEW_DESC sv = {DXGI_FORMAT_R32_FLOAT, D3D11_SRV_DIMENSION_TEXTURE2D};
        sv.Texture2D.MipLevels = 1;
        check(dev->CreateShaderResourceView(s.Get(), &sv, &depthSRV));
        makeVS("vs", &vs, true);
        makeVS("shadow", &vsShadow);
        makeVS("screen", &screen);
        makePS("ps", &ps);
        makePS("background", &psSky);
        makePS("hud", &psHUD);
        D3D11_BUFFER_DESC bd = {};
        bd.ByteWidth = sizeof(View);
        bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
        check(dev->CreateBuffer(&bd, nullptr, &cb));
        D3D11_RASTERIZER_DESC rd = {};
        rd.FillMode = D3D11_FILL_SOLID;
        rd.CullMode = D3D11_CULL_NONE;
        rd.DepthClipEnable = TRUE;
        check(dev->CreateRasterizerState(&rd, &raster));
        ctx->RSSetState(raster.Get());
        D3D11_BLEND_DESC bl = {};
        auto &r = bl.RenderTarget[0];
        r.BlendEnable = TRUE;
        r.SrcBlend = D3D11_BLEND_SRC_ALPHA;
        r.DestBlend = D3D11_BLEND_INV_SRC_ALPHA;
        r.BlendOp = D3D11_BLEND_OP_ADD;
        r.SrcBlendAlpha = D3D11_BLEND_ONE;
        r.DestBlendAlpha = D3D11_BLEND_ZERO;
        r.BlendOpAlpha = D3D11_BLEND_OP_ADD;
        r.RenderTargetWriteMask = 15;
        check(dev->CreateBlendState(&bl, &blend));
        D3D11_SAMPLER_DESC sd = {};
        sd.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR;
        sd.AddressU = sd.AddressV = sd.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP;
        sd.ComparisonFunc = D3D11_COMPARISON_NEVER;
        check(dev->CreateSamplerState(&sd, &linear));
        sd.Filter = D3D11_FILTER_COMPARISON_MIN_MAG_LINEAR_MIP_POINT;
        sd.ComparisonFunc = D3D11_COMPARISON_LESS_EQUAL;
        check(dev->CreateSamplerState(&sd, &cmp));
        ctx->PSSetSamplers(0, 1, linear.GetAddressOf());
        ctx->PSSetSamplers(1, 1, cmp.GetAddressOf());
        ctx->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        updateMesh();
        Canvas atlas(2048, 1920);
        for (auto &item : mesh.atlas)
        {
            auto t = item.second;
            auto str = utf8(item.first);
            atlas.text(str, t % 8 * 256, t / 8 * 80, 256, 80, (std::min)(60, 223 / int(str.size())));
        }
        upload(atlas, labels);
    }
    void updateMesh()
    {
        mesh.build(world);
        size_t count = mesh.solid.size();
        mesh.solid.insert(mesh.solid.end(), mesh.glass.begin(), mesh.glass.end());
        D3D11_BUFFER_DESC desc = {};
        desc.ByteWidth = UINT(mesh.solid.size() * sizeof(Vertex));
        desc.BindFlags = D3D11_BIND_VERTEX_BUFFER;
        D3D11_SUBRESOURCE_DATA data = {mesh.solid.data()};
        check(dev->CreateBuffer(&desc, &data, vertices.ReleaseAndGetAddressOf()));
        mesh.solid.resize(count);
        recast = true;
        dirty = false;
    }
    void drawHUD()
    {
        int k = world.target();
        std::wstring loc = L"教学楼外";
        if (std::abs(world.x) < world.a + 4.3f && std::abs(world.y) < world.b)
        {
            int f = int(world.z / world.height + .5f) + 1;
            loc = std::to_wstring(f) + L"F   /   ";
            if (std::abs(world.x) > world.a)
                loc += L"楼梯间";
            else if (std::abs(world.x) < world.a - 2 * std::abs(world.rooms.front().x + world.a) *
                                                       (world.rooms.size() / world.floors / 4) ||
                     std::abs(world.y) < world.c)
                loc += L"走廊";
            else
            {
                float dist = 100.f;
                int no = 0;
                for (auto &r : world.rooms)
                    if (r.number / 100 == f && world.y * r.y > 0 && std::abs(world.x - r.x) < dist)
                    {
                        no = r.number;
                        dist = std::abs(world.x - r.x);
                    }
                loc += std::to_wstring(no) + L" 教室";
            }
        }
        std::wstring prompt;
        if (k >= 0)
        {
            auto &o = world.boxes[k];
            prompt =
                std::wstring(L"E   ") + (o.open ? L"关闭" : L"打开") + (o.kind == 2 ? L"教室门" : L"窗户");
        }
        std::wstring state = loc + prompt + (help ? L"h" : L"") + (captured ? L"c" : L"");
        if (state == last)
            return;
        last = state;
        overlay.clear();
        auto gold = RGB(255, 207, 125);
        overlay.rect(24, 24, 276, 52);
        overlay.rect(24, 24, 4, 52, gold);
        overlay.text(L"ASCHOOL", 40, 24, 100, 52, 17, gold, false);
        overlay.text(loc, 151, 24, 143, 52, 16, RGB(249, 248, 242), false);
        overlay.rect(width / 2 - 3, height / 2 - 3, 7, 7);
        overlay.rect(width / 2 - 2, height / 2 - 2, 5, 5, RGB(254, 254, 254));
        if (!prompt.empty())
        {
            overlay.rect(width / 2 - 73, height / 2 + 31, 146, 40);
            overlay.text(prompt, width / 2 - 73, height / 2 + 31, 146, 40, 18, gold);
        }
        if (help)
        {
            overlay.rect(width / 2 - 344, height - 64, 688, 40);
            overlay.text(
                L"WASD  行走     Shift  快走     E  门窗     R  回入口     H  帮助     Esc  释放鼠标",
                width / 2 - 340, height - 64, 680, 40, 16);
        }
        if (!captured)
        {
            overlay.rect(width / 2 - 144, height / 2 - 31, 288, 62);
            overlay.text(L"单击继续探索    ·    Esc 退出", width / 2 - 144, height / 2 - 31, 288, 62, 18,
                         gold);
        }
        upload(overlay, hud);
    }
    void screenPass(ID3D11PixelShader *shaderPS)
    {
        ctx->IASetInputLayout(nullptr);
        ctx->VSSetShader(screen.Get(), nullptr, 0);
        ctx->PSSetShader(shaderPS, nullptr, 0);
        ctx->Draw(3, 0);
    }
    void render()
    {
        if (dirty)
            updateMesh();
        float a = world.yaw, b = world.pitch, aspect = float(width) / height, fov = .98f;
        auto dir = XMVectorSet(sinf(a) * cosf(b), cosf(a) * cosf(b), sinf(b), 0);
        auto eye = XMVectorSet(world.x, world.y, world.eye, 1), up = XMVectorSet(0, 0, 1, 0);
        auto right = XMVectorSet(cosf(a), -sinf(a), 0, 0);
        auto sun = XMVectorSet(-55, -76, 91, 0), center = XMVectorSet(0, 0, 5, 1);
        View v = {XMMatrixLookToRH(eye, dir, up) * XMMatrixPerspectiveFovRH(fov, aspect, .045f, 260),
                  XMMatrixLookAtLH(center + sun, center, up) * XMMatrixOrthographicLH(82, 82, 15, 230),
                  eye,
                  dir,
                  right * (tanf(fov / 2) * aspect),
                  XMVector3Cross(right, dir) * tanf(fov / 2),
                  XMVectorSet(world.a, world.b, world.height * world.floors, world.height)};
        ctx->UpdateSubresource(cb.Get(), 0, nullptr, &v, 0, 0);
        ctx->VSSetConstantBuffers(0, 1, cb.GetAddressOf());
        ctx->PSSetConstantBuffers(0, 1, cb.GetAddressOf());
        UINT stride = sizeof(Vertex), offset = 0, count = UINT(mesh.solid.size());
        ctx->IASetVertexBuffers(0, 1, vertices.GetAddressOf(), &stride, &offset);
        ctx->OMSetBlendState(nullptr, nullptr, ~0u);
        if (recast)
        {
            ID3D11ShaderResourceView *empty = nullptr;
            ctx->PSSetShaderResources(0, 1, &empty);
            D3D11_VIEWPORT vp = {0, 0, 2048, 2048, 0, 1};
            ctx->RSSetViewports(1, &vp);
            ctx->OMSetRenderTargets(0, nullptr, shadow.Get());
            ctx->ClearDepthStencilView(shadow.Get(), D3D11_CLEAR_DEPTH, 1, 0);
            ctx->IASetInputLayout(layout.Get());
            ctx->VSSetShader(vsShadow.Get(), nullptr, 0);
            ctx->PSSetShader(nullptr, nullptr, 0);
            ctx->Draw(count, 0);
            recast = false;
        }
        D3D11_VIEWPORT vp = {0, 0, float(width), float(height), 0, 1};
        ctx->RSSetViewports(1, &vp);
        ctx->OMSetRenderTargets(1, rt.GetAddressOf(), nullptr);
        screenPass(psSky.Get());
        ctx->ClearDepthStencilView(depth.Get(), D3D11_CLEAR_DEPTH, 1, 0);
        ctx->OMSetRenderTargets(1, rt.GetAddressOf(), depth.Get());
        ctx->PSSetShaderResources(0, 1, depthSRV.GetAddressOf());
        ctx->PSSetShaderResources(1, 1, labels.GetAddressOf());
        ctx->IASetInputLayout(layout.Get());
        ctx->VSSetShader(vs.Get(), nullptr, 0);
        ctx->PSSetShader(ps.Get(), nullptr, 0);
        ctx->Draw(count, 0);
        ctx->OMSetBlendState(blend.Get(), nullptr, ~0u);
        ctx->Draw(UINT(mesh.glass.size()), count);
        drawHUD();
        ctx->OMSetRenderTargets(1, rt.GetAddressOf(), nullptr);
        ctx->PSSetShaderResources(1, 1, hud.GetAddressOf());
        screenPass(psHUD.Get());
        if (swap)
            check(swap->Present(1, 0));
    }
    void save(const char *path)
    {
        D3D11_TEXTURE2D_DESC td;
        color->GetDesc(&td);
        td.Usage = D3D11_USAGE_STAGING;
        td.BindFlags = 0;
        td.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        ComPtr<ID3D11Texture2D> copy;
        check(dev->CreateTexture2D(&td, nullptr, &copy));
        ctx->CopyResource(copy.Get(), color.Get());
        D3D11_MAPPED_SUBRESOURCE s;
        check(ctx->Map(copy.Get(), 0, D3D11_MAP_READ, 0, &s));
        BITMAPFILEHEADER hdr = {};
        BITMAPINFOHEADER bi = {};
        hdr.bfType = 0x4d42;
        hdr.bfOffBits = sizeof(hdr) + sizeof(bi);
        hdr.bfSize = hdr.bfOffBits + width * height * 4;
        bi.biSize = sizeof(bi);
        bi.biWidth = width;
        bi.biHeight = -height;
        bi.biPlanes = 1;
        bi.biBitCount = 32;
        std::ofstream out(path, std::ios::binary);
        out.write((char *)&hdr, sizeof(hdr));
        out.write((char *)&bi, sizeof(bi));
        for (int y = 0; y < height; y++)
        {
            auto p = (unsigned char *)s.pData + s.RowPitch * y;
            for (int x = 0; x < width; x++, p += 4)
            {
                char px[] = {(char)p[2], (char)p[1], (char)p[0], (char)255};
                out.write(px, 4);
            }
        }
        ctx->Unmap(copy.Get(), 0);
    }
};
static POINT middle(HWND win)
{
    POINT p{width / 2, height / 2};
    ClientToScreen(win, &p);
    return p;
}
static void capture(HWND win, bool on)
{
    if (captured == on)
        return;
    captured = on;
    if (on)
    {
        auto p = middle(win);
        SetCursorPos(p.x, p.y);
        ShowCursor(FALSE);
    }
    else
        ShowCursor(TRUE);
}
static LRESULT CALLBACK events(HWND win, UINT msg, WPARAM key, LPARAM data)
{
    switch (msg)
    {
    case WM_ACTIVATE:
        active = LOWORD(key) != WA_INACTIVE;
        if (!active)
            capture(win, false);
        break;
    case WM_LBUTTONDOWN:
        capture(win, true);
        return 0;
    case WM_KEYDOWN:
        if (data & (1 << 30))
            break;
        if (key == VK_ESCAPE)
        {
            if (captured)
                capture(win, false);
            else
                DestroyWindow(win);
        }
        if (key == 'H')
            help = !help;
        if (key == 'R')
            world.reset();
        if (key == 'E' && captured && world.toggle(world.target()))
            dirty = true;
        return 0;
    case WM_DESTROY:
        capture(win, false);
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(win, msg, key, data);
}
int WINAPI wWinMain(HINSTANCE inst, HINSTANCE, LPWSTR args, int)
{
    bool preview = std::wstring(args) == L"--preview";
    try
    {
        wchar_t exe[MAX_PATH];
        GetModuleFileNameW(nullptr, exe, MAX_PATH);
        fs::current_path(fs::path(exe).parent_path());
        std::ifstream file("Content/Generated/teaching_01.scene");
        if (!world.load(file))
            throw std::runtime_error("Missing/invalid scene. Run python Tools/generate.py first.");
        if (preview)
        {
            fs::create_directories("Preview");
            captured = true;
            Renderer r;
            r.init(nullptr);
            r.render();
            r.save("Preview/Entrance.bmp");
            world.x = -world.a + 1.21f;
            world.y = world.b - .62f;
            world.yaw = 2.49f;
            world.pitch = -.15f;
            r.render();
            r.save("Preview/Classroom.bmp");
            world.x = -world.a + 2;
            world.y = -.6f;
            world.yaw = 1.54f;
            world.pitch = 0;
            r.render();
            r.save("Preview/Corridor.bmp");
            world.x = world.a + 3.12f;
            world.y = -2.6f;
            world.yaw = -.12f;
            world.pitch = .02f;
            r.render();
            r.save("Preview/Stairs.bmp");
            return 0;
        }
        SetProcessDPIAware();
        if (GetSystemMetrics(SM_CYSCREEN) < 820)
        {
            width = 1024;
            height = 576;
        }
        WNDCLASSW wc = {};
        wc.hInstance = inst;
        wc.lpszClassName = L"ASchoolPlayer";
        wc.lpfnWndProc = events;
        wc.hCursor = LoadCursor(nullptr, IDC_ARROW);
        RegisterClassW(&wc);
        DWORD style = WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX;
        RECT rect{0, 0, width, height};
        AdjustWindowRect(&rect, style, FALSE);
        HWND win = CreateWindowW(wc.lpszClassName, L"ASchool   /   第一教学楼    ·    V0.1", style,
                                 CW_USEDEFAULT, CW_USEDEFAULT, rect.right - rect.left, rect.bottom - rect.top,
                                 nullptr, nullptr, inst, nullptr);
        if (!win)
            throw std::runtime_error("CreateWindow failed");
        Renderer r;
        r.init(win);
        ShowWindow(win, SW_SHOW);
        capture(win, active);
        auto now = std::chrono::steady_clock::now();
        while (true)
        {
            MSG msg;
            while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE))
            {
                if (msg.message == WM_QUIT)
                    return 0;
                TranslateMessage(&msg);
                DispatchMessageW(&msg);
            }
            auto t = std::chrono::steady_clock::now();
            float dt = std::min(.08f, std::chrono::duration<float>(t - now).count());
            now = t;
            if (!active)
            {
                Sleep(30);
                continue;
            }
            if (captured)
            {
                POINT p;
                GetCursorPos(&p);
                auto mid = middle(win);
                SetCursorPos(mid.x, mid.y);
                world.yaw += (p.x - mid.x) * .0022f;
                world.pitch = std::clamp(world.pitch - (p.y - mid.y) * .0022f, -1.44f, 1.44f);
                auto down = [](int k) { return (GetAsyncKeyState(k) & 0x8000) ? 1.f : 0.f; };
                world.walk(down('W') - down('S'), down('D') - down('A'), dt * (down(VK_SHIFT) ? 5.0f : 2.7f),
                           dt);
            }
            r.render();
        }
    }
    catch (const std::exception &e)
    {
        std::ofstream("ASchool.log") << e.what();
        if (!preview)
            MessageBoxA(nullptr, e.what(), "ASchool", MB_ICONERROR);
        return 1;
    }
}
