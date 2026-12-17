#version 330
uniform vec2 resolution;
uniform float time;
uniform sampler2D titles;
uniform sampler2D previous;
uniform float reveal;
uniform float scene;
out vec4 fragColor;

mat2 rot(float a) { return mat2(cos(a),-sin(a),sin(a),cos(a)); }
float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
vec3 cyan=vec3(.20,.88,.91), purple=vec3(.59,.35,.98);

// An invented city grid, animated as a game board. No map tiles or external assets.
vec3 city(vec2 p) {
    vec3 col=vec3(.024,.034,.055);
    col+=vec3(.018,.045,.064)*exp(-length(p-vec2(.7,.1))*.8);
    vec2 q=rot(.20)*p*3.2+vec2(time*.035,0.);
    vec2 g=abs(fract(q)-.5);
    float street=1.-smoothstep(.012,.025,min(g.x,g.y));
    float block=hash(floor(q));
    col+=vec3(.045,.07,.09)*street;
    col+=vec3(.012,.019,.03)*step(.42,block)*(1.-street);
    float diagonal=1.-smoothstep(.018,.04,abs(sin((p.y-p.x*.36)*3.4)));
    col+=cyan*.12*diagonal;
    for(int i=0;i<6;i++) {
        float f=float(i);
        vec2 pos=vec2(.25+sin(f*2.7)*1.45,cos(f*2.1)*.8);
        float d=length(p-pos);
        vec3 tint=mix(purple,cyan,step(2.5,f));
        col+=tint*.6*exp(-d*70.);
        float ring=abs(d-mod(time*.17+f*.16,.95));
        col+=tint*.12*(1.-smoothstep(.002,.009,ring))*exp(-d*2.);
    }
    col+=purple*.14*exp(-length(p-vec2(1.,-.8))*1.5);
    return col;
}

float shape(vec3 p) {
    p.xy*=rot(.12*sin(time*.6));
    p.xz*=rot(.3*sin(time*.34));
    p.yz*=rot(.23*cos(time*.4));
    float wave=.055*sin(p.x*4.+time*1.7)*sin(p.y*3.5-time*.9);
    float ring=length(vec2(length(p.xy)-.73,p.z))-.245-wave;
    // Liquid satellite merges into the ring with a smooth union.
    vec3 satellite=p-vec3(.8*cos(time*.8),.8*sin(time*.8),.1);
    float ball=length(satellite)-.28;
    float h=clamp(.5+.5*(ball-ring)/.30,0.,1.);
    return mix(ball,ring,h)-.30*h*(1.-h);
}
vec3 normalAt(vec3 p) {
    vec2 e=vec2(.002,0.);
    return normalize(vec3(shape(p+e.xyy)-shape(p-e.xyy),shape(p+e.yxy)-shape(p-e.yxy),shape(p+e.yyx)-shape(p-e.yyx)));
}
vec3 studio(vec3 r) {
    vec3 c=vec3(.035,.06,.09);
    float strip=pow(max(0.,1.-abs(r.x*.6+r.y*.8-.35)),40.);
    c+=vec3(.85,.98,1.)*strip*1.8;
    c+=purple*.8*pow(max(0.,dot(r,normalize(vec3(-1.,-.4,1.)))),18.);
    c+=cyan*.9*pow(max(0.,dot(r,normalize(vec3(1.,.2,.6)))),22.);
    return c;
}
vec4 typeAt(sampler2D tex,vec2 uv) { return texture(tex,vec2(uv.x,1.-uv.y)); }
void main() {
    vec2 uv=gl_FragCoord.xy/resolution;
    vec2 p=(gl_FragCoord.xy-.5*resolution)/resolution.y*2.;
    vec3 col=city(p);
    // The fluid sweep also distorts the title layer during each transition.
    float sweep=exp(-pow((uv.x-(reveal*1.5-.25))/.085,2.))*sin(3.14159*reveal);
    vec2 tuv=uv+vec2(.025,.012)*sweep*sin(uv.y*17.+time*3.);
    float mask=smoothstep(-.08,.08,reveal*1.35-.15-uv.x);
    if(reveal>.999) mask=1.;
    vec4 old=typeAt(previous,tuv), now=typeAt(titles,tuv);
    vec4 typography=mix(old,now,mask);
    // Text is placed behind the glass so refraction really bends the graphics.
    col=mix(col,typography.rgb,typography.a);
    vec2 center=vec2(.91,.02);
    float entrance=smoothstep(0.,1.8,time);
    float exitScale=1.-.32*smoothstep(13.4,15.,time);
    vec3 ro=vec3((p-center)/exitScale,3.7);
    vec3 rd=vec3(0.,0.,-1.);
    float travel=0.;
    bool hit=false;
    vec3 pos;
    for(int i=0;i<72;i++) {
        pos=ro+rd*travel;
        float d=shape(pos);
        if(d<.0015) { hit=true; break; }
        travel+=max(.002,d*.8);
        if(travel>6.) break;
    }
    if(hit) {
        vec3 n=normalAt(pos);
        float fres=pow(1.-max(dot(n,-rd),0.),3.);
        vec2 offset=n.xy*(.14+.13*(1.-n.z));
        vec2 refUV=uv+offset*.32;
        vec3 refracted=city(p+offset);
        vec4 tx=mix(typeAt(previous,refUV),typeAt(titles,refUV),mask);
        refracted=mix(refracted,tx.rgb,tx.a);
        vec3 reflection=studio(reflect(rd,n));
        vec3 glass=mix(refracted*vec3(.83,.97,1.1),reflection,.25+.65*fres);
        // Small RGB offsets suggest dispersion along the curved glass edge.
        glass.r+=studio(reflect(rd,normalize(n+vec3(.018,0.,0.)))).r*.08;
        glass.b+=studio(reflect(rd,normalize(n-vec3(.018,0.,0.)))).b*.08;
        glass+=vec3(.50,.85,.95)*pow(1.-abs(n.z),12.)*.45;
        col=mix(col,glass,entrance);
    }
    col+=cyan*sweep*.15;
    col*=1.-.20*pow(length((uv-.5)*vec2(1.,.8)),1.4);
    float grain=(hash(gl_FragCoord.xy+fract(time)*100.)-.5)/255.;
    col+=grain;
    col*=smoothstep(0.,.65,time)*(1.-smoothstep(17.25,18.,time));
    fragColor=vec4(pow(max(col,0.),vec3(.88)),1.);
}
