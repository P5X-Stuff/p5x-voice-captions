using System;
using System.IO;
using System.Reflection;
using BepInEx;
using BepInEx.Logging;
using BepInEx.Unity.IL2CPP;
using UnityEngine;

namespace P5XVoiceCaptions;

[BepInPlugin(PluginId, "Voice Captions", LoaderVersion)]
public sealed partial class Plugin : BasePlugin
{
    public const string PluginId = "p5x.voicecaptions";

    public override void Load()
    {
        try
        {
            var multiline = Config.Bind("Captions", "EnableMultiline", true,
                "Automatically split long captions to improve readability. Restart to apply.");
            var maxLines = Config.Bind("Captions", "MaxLines", 2,
                new BepInEx.Configuration.ConfigDescription("Maximum lines per title. Restart to apply.",
                    new BepInEx.Configuration.AcceptableValueRange<int>(1, 2)));
            var directory = Path.Combine(Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location)!, "Captions");
            string summary = "";
            var data = CaptionCatalog.Load(directory, message => Log.LogWarning(message),
                counts => summary = counts, multiline.Value ? maxLines.Value : 1);
            if (data.Length == 0)
            {
                Log.LogWarning("No valid captions found. Gallery left unchanged.");
                return;
            }

            GalleryLoader.Initialize(Log, data);
            AddComponent<GalleryLoader>();
            Log.LogInfo($"Voice Captions {PluginVersion} loaded. {summary}.");
        }
        catch (Exception ex)
        {
            Log.LogError($"Gallery captions unavailable: {ex.Message}");
        }
    }
}

public sealed class GalleryLoader : MonoBehaviour
{
    private static ManualLogSource logger = null!;
    private static string script = "";
    private static long nextAttempt;

    public GalleryLoader(IntPtr pointer) : base(pointer) { }

    internal static void Initialize(ManualLogSource log, string data)
    {
        logger = log;
        using var reader = new StreamReader(Assembly.GetExecutingAssembly()
            .GetManifestResourceStream("Gallery.lua") ?? throw new InvalidDataException("Gallery.lua"));
        script = data + reader.ReadToEnd();
    }

    // Wait only for Lua startup. Once armed, the Lua loader and binder own
    // all subsequent work, including character switches.
    public void Update()
    {
        long now = Environment.TickCount64;
        if (now < nextAttempt) return;
        nextAttempt = now + 500;
        try
        {
            var state = LuaClient.GetMainState();
            if (state == null || state.GetLuaStatePtr() == IntPtr.Zero) return;
            state.DoString(script, "VoiceCaptions.Gallery");
            var status = state["__p5xVoiceCaptionsLoader_v1"]?.ToString();
            if (status == "waiting for package") return;
            enabled = false;
            script = "";
            if (status != "ready") logger.LogWarning(status ?? "Gallery setup returned no status.");
        }
        catch (Exception ex)
        {
            enabled = false;
            logger.LogWarning($"Gallery setup stopped: {ex}");
        }
    }
}
