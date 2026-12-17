#version 330
uniform sampler2D source;
uniform sampler2D other;
uniform float blend;
uniform vec2 direction;
uniform vec2 resolution;
out vec4 fragColor;
vec3 readAt(vec2 uv) {return mix(texture(source,uv).rgb,texture(other,uv).rgb,blend);}
void main() {
    vec2 uv=gl_FragCoord.xy/resolution;
    vec3 c=readAt(uv)*.227027;
    c+=readAt(uv+direction*1.384615)*.316216;
    c+=readAt(uv-direction*1.384615)*.316216;
    c+=readAt(uv+direction*3.230769)*.070270;
    c+=readAt(uv-direction*3.230769)*.070270;
    fragColor=vec4(c,1.);
}
