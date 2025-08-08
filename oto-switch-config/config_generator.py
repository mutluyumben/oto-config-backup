import os

def generate_config(user_data):
    switch_type = user_data["switch_turu"]
    tesis_kodu = user_data["tesis_kodu"]
    okul_adi = user_data["okul_adi"]
    switch_no = user_data["switch_no"]
    switch_ip = user_data["ip_adresi"]
    router_ip = user_data.get("router_ip", "10.x.x.x")
    okul_param = user_data.get("okul_parametresi", "yy")
    port_assignments = user_data.get("port_assignments", {})

    # Config template dosyasını oku
    with open(f"templates/switch_{switch_type}.txt", "r", encoding="utf-8") as f:
        config = f.read()

    # Değiştirilecek alanları düzenle
    sysname = f"sysname {tesis_kodu}-{okul_adi}-{switch_no}"
    config = config.replace("sysname <TesisKodu-OkulAdı-SWNo>", sysname)
    config = config.replace("ip route-static 0.0.0.0 0.0.0.0 10.x.x.x", f"ip route-static 0.0.0.0 0.0.0.0 {router_ip}")
    config = config.replace("10.x.x.x", switch_ip)
    config = config.replace("yy", f"\"{okul_param}\"")

    # Seçilen portlara göre yeni blokları ekle
    port_blocks = generate_interface_blocks(port_assignments)
    config = config.replace("#PORT_CONFIG_BLOCK#", port_blocks)

    # Yeni config dosyasını oluştur
    output_path = f"generated_configs/{okul_adi}_{switch_no}.txt"
    os.makedirs("generated_configs", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(config)

    return output_path


def generate_interface_blocks(assignments):
    templates = {
        "AP": ap_template,
        "AP RESERVED": ap_reserved_template,
        "IDARI": idari_template,
        "IDARI RESERVED": idari_reserved_template,
        "DOWNLINK": downlink_template,
        "YEGITEK": yegitek_template,
        "ET": et_template
    }

    blocks = []
    for port_type, ports in assignments.items():
        if not ports:
            continue

        ports.sort()
        ranges = group_into_ranges(ports)

        for r in ranges:
            if r[0] == r[1]:
                port_range = f"GigabitEthernet0/0/{r[0]}"
            else:
                port_range = f"GigabitEthernet0/0/{r[0]} to GigabitEthernet0/0/{r[1]}"
            block = templates[port_type].replace("{range}", port_range)
            blocks.append(block)

    return "\n#\n".join(blocks)


def group_into_ranges(port_list):
    ranges = []
    start = end = None
    for port in port_list:
        if start is None:
            start = end = port
        elif port == end + 1:
            end = port
        else:
            ranges.append((start, end))
            start = end = port
    if start is not None:
        ranges.append((start, end))
    return ranges


# Şablon bloklar
ap_template = """interface range {range} 
description ***  AP ***
port link-type trunk
port trunk pvid vlan 10
port trunk allow-pass vlan 10 to 11 30 50 60
loopback-detect enable
stp root-protection
stp edged-port enable
storm-control broadcast min-rate percent 100 max-rate percent 100
poe power-off time-range POE    
quit"""

ap_reserved_template = """interface range {range} 
description ***  AP RESERVED ***
port link-type trunk
port trunk pvid vlan 10
port trunk allow-pass vlan 10 to 11 30 50 60
loopback-detect enable
stp root-protection
stp edged-port enable
storm-control broadcast min-rate percent 100 max-rate percent 100
poe power-off time-range POE
quit"""

idari_template = """interface range {range} 
description *** IDARI ***
port link-type access
port default vlan 20
loopback-detect enable
stp root-protection
stp edged-port enable
port-security enable
port-security protect-action protect
port-security max-mac-num 1
port-security aging-time 10
storm-control broadcast min-rate percent 100 max-rate percent 100
undo poe enable
quit"""

idari_reserved_template = """interface range {range} 
description *** IDARI-RESERVED ***
port link-type access
port default vlan 20
loopback-detect enable
stp root-protection
stp edged-port enable
port-security enable
port-security protect-action protect
port-security max-mac-num 1
port-security aging-time 10
storm-control broadcast min-rate percent 100 max-rate percent 100
undo poe enable
quit"""

downlink_template = """interface range {range}
description *** DOWNLINK ***
port link-type trunk
port trunk allow-pass vlan 2 to 4094
undo poe enable
quit"""

yegitek_template = """interface range {range}
description *** Yegitek ***
port link-type trunk
port trunk allow-pass vlan 2 to 4094
undo poe enable
quit"""

et_template = """interface range {range}
description *ET*
port link-type access
port default vlan 11
stp edged-port enable
poe power-off time-range POE
port-security enable
port-security protect-action protect
port-security aging-time 5
storm-control broadcast min-rate 1488095 max-rate 1488095
quit"""
