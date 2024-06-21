import global_data

def run():
    print(global_data.gl)
    global_data.gl = "abc"
    global_data.glc.set_data(123)