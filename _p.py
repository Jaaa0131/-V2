import io
p1="extracts/06_11403292null01f7fa85b13b12bf.md"
t=open(p1,encoding="utf-8").read().replace("> 我说剩下的你来说","> 我就说剩下的你来说")
open(p1,"w",encoding="utf-8").write(t)
p2="extracts/06_如何打造一秒吸引女生的展示面.md"
t=open(p2,encoding="utf-8").read()
t=t.replace("> 所以说这时候展示面它扮演的是一个阶梯性的,就是说比如我们楼梯的阶级,一级、二级、三级、四级","> 所以这时候展示面它扮演的是一个阶梯性的,就是说比如我们楼梯的阶级,一级、二级、三级、四级")
t=t.replace("> 就是说我看完你的展示面,我就大概知道你是一个什么样的人","> 就说我看完你的展示面,我就大概知道你是一个什么样的人")
open(p2,"w",encoding="utf-8").write(t)
print("patched")
