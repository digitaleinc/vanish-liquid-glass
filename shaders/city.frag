#version 330
uniform vec2 resolution;
uniform float time;
out vec4 fragColor;
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
mat2 rot(float a){return mat2(cos(a),-sin(a),sin(a),cos(a));}
void main(){
    // A continuously moving, original schematic city; safe default when no footage is supplied.
    vec2 uv=gl_FragCoord.xy/resolution;
    vec2 p=(uv-.5)*vec2(resolution.x/resolution.y,1.)*7.;
    p=rot(.24+time*.006)*p+vec2(time*.075,time*.025);
    vec2 cell=floor(p), f=fract(p);
    float seed=hash(cell);
    vec3 col=vec3(.055,.105,.13);
    float building=step(.12,f.x)*step(f.x,.87)*step(.14,f.y)*step(f.y,.85);
    col+=vec3(.05,.085,.10)*building*(.5+seed);
    float roof=step(.18,f.x)*step(f.x,.77)*step(.22,f.y)*step(f.y,.75);
    col+=vec3(.04,.06,.07)*roof;
    float windows=step(.7,fract(f.x*9.))*step(.65,fract(f.y*9.))*building;
    col+=vec3(.12,.18,.15)*windows*step(.4,seed);
    float river=exp(-pow((p.y-.6*sin(p.x*.55))/ .33,4.));
    col=mix(col,vec3(.055,.20,.24)+vec3(.02,.04,.05)*sin(p.x*3.+time*.4),river*.8);
    float road=1.-smoothstep(.025,.055,min(abs(f.x-.025),abs(f.y-.025)));
    col+=vec3(.12,.19,.22)*road*(1.-river);
    for(int i=0;i<8;i++){
        float k=float(i);
        vec2 c=vec2(mod(time*.25+k*1.45,12.)-6.,floor(k*.79)-3.+.025);
        float d=length(p-c);
        col+=vec3(.5,.8,.85)*exp(-d*40.);
    }
    vec2 marker=vec2(1.7,.8);
    float dst=length(p-marker);
    col+=vec3(.18,.75,.85)*exp(-dst*6.);
    float ring=abs(dst-mod(time*.3,2.5));
    col+=vec3(.15,.65,.75)*(1.-smoothstep(.006,.018,ring))*exp(-dst);
    col*=.78+.22*(1.-length(uv-.5));
    fragColor=vec4(col,1.);
}
