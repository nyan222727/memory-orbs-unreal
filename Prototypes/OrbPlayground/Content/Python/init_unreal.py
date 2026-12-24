import unreal
import orb_playground

if unreal.is_editor():
    unreal.register_slate_post_tick_callback(orb_playground.on_tick)
