using System;

public static class LuaClient
{
    public static LuaInterface.LuaState GetMainState() => throw new NotSupportedException();
}

namespace LuaInterface
{
    public class LuaState
    {
        public IntPtr GetLuaStatePtr() => throw new NotSupportedException();
        public void DoString(string script, string name) => throw new NotSupportedException();
        public Il2CppSystem.Object this[string key] => throw new NotSupportedException();
        public static bool operator ==(LuaState a, LuaState b) => throw new NotSupportedException();
        public static bool operator !=(LuaState a, LuaState b) => throw new NotSupportedException();
        public override bool Equals(object obj) => throw new NotSupportedException();
        public override int GetHashCode() => throw new NotSupportedException();
    }
}
