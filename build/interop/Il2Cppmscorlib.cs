// Compile-time signatures only. The installed game's interop DLLs supply the implementations.
[assembly: System.Reflection.AssemblyVersion("4.0.0.0")]
namespace Il2CppSystem;
public class Object : Il2CppInterop.Runtime.InteropTypes.Il2CppObjectBase
{
    public Object(System.IntPtr pointer) : base(pointer) { }
    public new virtual string ToString() => throw new System.NotSupportedException();
}
