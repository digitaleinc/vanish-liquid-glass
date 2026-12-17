#version 330
uniform vec2 resolution;
uniform float time;
out vec4 fragColor;
mat2 rot(float a){return mat2(cos(a),-sin(a),sin(a),cos(a));}
float cloud(vec2 p,vec2 c,vec2 stretch,float angle){
    vec2 q=rot(angle)*(p-c);
    return exp(-dot(q/stretch,q/stretch)*1.7);
}
void main(){
    vec2 uv=gl_FragCoord.xy/resolution;
    vec2 p=(uv-.5)*vec2(resolution.x/resolution.y,1.);
    float t=time*.36;
    // Soft silver volume moves continuously behind the lens on an almost-black stage.
    vec2 c=vec2(.28*sin(t*.73),.15*cos(t*.83));
    float soft=cloud(p,c,vec2(.52,.31),t*.31);
    float ribbon=cloud(p,c+vec2(.13*cos(t),-.13),vec2(.64,.12),-.55+t*.24);
    float haze=cloud(p,vec2(-.38*cos(t*.51),.18*sin(t*.64)),vec2(.34,.54),.5);
    // A moving charcoal silhouette occludes the light and makes the depth perceptible.
    float shade=cloud(p,vec2(.23*cos(t*.79),.18*sin(t*.72)),vec2(.22,.44),.4+t*.15);
    vec3 col=vec3(.007,.008,.011);
    col+=vec3(.32,.34,.39)*soft+vec3(.15,.17,.20)*ribbon;
    col+=vec3(.055,.065,.09)*haze;
    col*=1.-shade*.84;
    col*=1.-.40*smoothstep(.35,1.,length(p));
    fragColor=vec4(col,1.);
}
