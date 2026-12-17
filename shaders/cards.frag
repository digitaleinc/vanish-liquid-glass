#version 330
uniform vec2 resolution;
uniform sampler2D background_a;
uniform sampler2D background_b;
uniform sampler2D blurred;
uniform sampler2DArray content_a;
uniform sampler2DArray content_b;
uniform vec4 panel;
uniform float radius;
uniform float refraction;
uniform vec4 tint;
uniform float transition;
uniform float local_time;
uniform float opacity;
uniform float first_scene;
uniform float last_fade;
uniform int count_a;
uniform int count_b;
uniform float delays_a[16];
uniform float delays_b[16];
uniform float time;
out vec4 fragColor;

float rounded(vec2 p,vec2 halfSize,float r) {
    vec2 q=abs(p)-halfSize+r;
    return min(max(q.x,q.y),0.)+length(max(q,0.))-r;
}
vec3 bg(vec2 uv) {
    return mix(texture(background_a,clamp(uv,0.,1.)).rgb,
               texture(background_b,clamp(uv,0.,1.)).rgb,transition);
}
void main() {
    vec2 uv=vec2(gl_FragCoord.x/resolution.x,1.-gl_FragCoord.y/resolution.y);
    vec2 px=uv*resolution;
    vec2 center=panel.xy*resolution;
    vec2 halfSize=panel.zw*resolution*.5;
    vec2 p=px-center;
    float r=min(radius*resolution.y,min(halfSize.x,halfSize.y));
    float d=rounded(p,halfSize,r);
    float aa=max(fwidth(d),.7);
    float mask=1.-smoothstep(-aa,aa,d);
    float scale=resolution.y/720.;
    vec3 col=bg(uv)*.88;
    float shadow=exp(-max(rounded(p-vec2(0.,14.)*scale,halfSize,r),0.)/(22.*scale));
    col*=1.-shadow*.24*opacity;
    if(d<2.) {
        vec2 e=vec2(.6,0.);
        vec2 n=normalize(vec2(rounded(p+e.xy,halfSize,r)-rounded(p-e.xy,halfSize,r),
                              rounded(p+e.yx,halfSize,r)-rounded(p-e.yx,halfSize,r))+1e-6);
        float depth=max(-d,0.);
        float bevel=exp(-depth/(10.*scale));
        vec2 curved=uv-n*bevel*refraction*.022;
        // Gentle interior magnification plus strong curved-edge displacement.
        vec2 zoomUV=panel.xy+(curved-panel.xy)*.965;
        vec3 sharp=bg(zoomUV);
        vec3 soft=texture(blurred,clamp(zoomUV,0.,1.)).rgb;
        vec3 glass=mix(sharp,soft,.86);
        glass=mix(glass,tint.rgb,tint.a);
        vec2 light=normalize(vec2(-.7+sin(time*.29)*.55,-1.));
        float gleam=pow(max(0.,dot(n,light)),4.);
        float lower=pow(max(0.,dot(n,normalize(vec2(1.,.5)))),6.);
        float rim=exp(-abs(d+1.*scale)/(.65*scale));
        glass+=vec3(.90,.94,1.)*(rim*(.055+.30*gleam)+bevel*.065*gleam);
        glass+=vec3(.76,.82,.94)*lower*exp(-depth/(3.*scale))*.095;
        float movingReflection=exp(-pow((p.x/halfSize.x-.72*sin(time*.31))/.24,2.));
        glass+=vec3(.78,.84,.95)*movingReflection*exp(-depth/(5.*scale))*.10;
        glass+=vec3(1.)*pow(max(0.,1.-abs(p.y/halfSize.y+.66)),14.)*.007;
        vec2 cuv=(p+halfSize)/(2.*halfSize);
        vec4 ink=vec4(0.);
        for(int i=0;i<16;i++) {
            if(i<count_a && first_scene<.5) {
                vec4 a=texture(content_a,vec3(cuv,float(i)));
                float gone=1.-smoothstep(0.,.32,local_time);
                a*=gone;
                ink.rgb=ink.rgb*(1.-a.a)+a.rgb; ink.a=ink.a+a.a*(1.-ink.a);
            }
        }
        // Composite each incoming element separately: upward glide + staggered fade.
        for(int i=0;i<16;i++) {
            if(i<count_b) {
                float start=delays_b[i];
                float f=smoothstep(start,start+.38,local_time);
                vec2 at=cuv-vec2(0.,.035*(1.-f));
                vec4 b=texture(content_b,vec3(at,float(i)));
                b*=f*step(0.,at.y)*step(at.y,1.);
                // Ink is accumulated in premultiplied form, then applied once.
                ink.rgb=ink.rgb*(1.-b.a)+b.rgb;
                ink.a=ink.a+b.a*(1.-ink.a);
            }
        }
        glass=glass*(1.-ink.a)+ink.rgb;
        col=mix(col,glass,mask*opacity);
    }
    // Optical bloom outside the silhouette, kept subtle enough for live footage.
    col+=vec3(.75,.85,1.)*exp(-abs(d)/6.)*.024*opacity;
    col*=last_fade;
    fragColor=vec4(clamp(col,0.,1.),1.);
}
