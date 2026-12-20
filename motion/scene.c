// SPDX-License-Identifier: MIT
// Linux ARM64 target for the 0.2.0 MCU display. One instance per panel.
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
#define MAX(a,b) ((a)>(b)?(a):(b))
#define MIN(a,b) ((a)<(b)?(a):(b))
#define COUNT_OF(a) (sizeof(a)/sizeof((a)[0]))
#define furi_check(x) do{if(!(x))__builtin_trap();}while(0)
#define EXPORT(name)
typedef struct {int id,width;} Image;
typedef int Clay_ElementId;
typedef struct {int x,y,width,height;} Clay_BoundingBox;
typedef struct {unsigned now,delay;} Canvas;
typedef struct {void (*render)(Canvas*,const Clay_BoundingBox*,void*); void *context;} ClayCustomElement;
typedef void (*Sprite)(int,int,int,int,int);
static Sprite sprite;
void on_sprite(Sprite callback){sprite=callback;}
static void canvas_draw_image(Canvas*c,int x,int y,const Image*img,bool mirror,uint8_t alpha){
    sprite(img->id,x,y,mirror,alpha);
}
static uint32_t canvas_get_render_time(Canvas*c){return c->now;}
static void canvas_request_redraw(Canvas*c,unsigned delay){c->delay=delay;}
#define fabsf __builtin_fabsf
#define ceilf __builtin_ceilf
static float roundf(float a){return (int)(a<0?a-0.5f:a+0.5f);}
#define lroundf roundf
static float fmodf(float a,float b){return a-b*(int)(a/b);}
void *memcpy(void*d,const void*s,size_t n){
    for(size_t i=0;i<n;i++)((char*)d)[i]=((const char*)s)[i];
    return d;
}
static uint64_t arena[128];
static size_t used;
static void *malloc(size_t n){
    void *p=&arena[used];
    used+=(n+7)/8;
    furi_check(used<=COUNT_OF(arena));
    return p;
}
static void free(void *p){}
#include "parallax.inc"
#include "scene.inc"


static Parallax *scene;
EXPORT("reset") void reset(void){
    for(unsigned i=0;i<used;i++)arena[i]=0;
    used=0;
    scene=parallax_alloc(home_scene_layers,COUNT_OF(home_scene_layers),HOME_SCENE_WIDTH);
    parallax_set_origin(scene,HOME_SCENE_X,HOME_SCENE_Y);
}
EXPORT("draw") unsigned draw(unsigned time,float speed){
    Canvas c={time,1000};
    Clay_BoundingBox box={0,0,256,144};
    parallax_set_speed(scene,speed);
    parallax_render(&c,&box,scene);
    return c.delay;
}
