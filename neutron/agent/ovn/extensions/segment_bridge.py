# Copyright (c) 2026 Red Hat, Inc.
# All Rights Reserved.
#
#    Licensed under the Apache License, Version 2.0 (the "License"); you may
#    not use this file except in compliance with the License. You may obtain
#    a copy of the License at
#
#         http://www.apache.org/licenses/LICENSE-2.0
#
#    Unless required by applicable law or agreed to in writing, software
#    distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
#    WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
#    License for the specific language governing permissions and limitations
#    under the License.
#
# Licensed under the Apache License, Version 2.0

import re

from oslo_log import log as logging

from neutron.agent.ovn.extensions import extension_manager

LOG = logging.getLogger(__name__)

EXT_NAME = 'segment_bridge'


def parse_ovn_bridge_mappings(mappings_value):
    """Parse ovn-bridge-mappings string into list[(physnet, bridge)].

    Example:
      "physnet1:br-ex-100,physnet2:br-provider-200"
      -> [("physnet1", "br-ex-100"), ("physnet2", "br-provider-200")]
    """
    if not mappings_value:
        return []

    parsed = []
    for item in mappings_value.split(','):
        item = item.strip()
        if not item or ':' not in item:
            continue
        physnet, bridge = item.split(':', 1)
        physnet = physnet.strip()
        bridge = bridge.strip()
        if physnet and bridge:
            parsed.append((physnet, bridge))
    return parsed


def ordered_prefixes(prefixes):
    """Return prefixes sorted longest-first and without empty values."""
    return sorted([p for p in (prefixes or []) if p], key=len, reverse=True)


def matching_prefix(bridge_name, prefixes):
    """Return the best matching prefix for bridge_name or None."""
    for prefix in ordered_prefixes(prefixes):
        if bridge_name.startswith(prefix):
            return prefix
    return None


def trunk_bridge_from_prefix(prefix):
    """Derive trunk bridge from segment prefix.

    'br-ex-' -> 'br-ex'
    """
    if not prefix or not prefix.endswith('-'):
        return None
    return prefix[:-1]


def vlan_from_bridge_name(bridge_name, prefix):
    """Extract VLAN id from '<prefix><vlan>' bridge name."""
    if not bridge_name.startswith(prefix):
        return None
    suffix = bridge_name[len(prefix):]
    if not re.fullmatch(r'\d+', suffix or ''):
        return None
    vlan = int(suffix)
    if vlan < 1 or vlan > 4094:
        return None
    return vlan


def desired_specs_from_mappings(mappings_value, prefixes):
    """Build desired specs list from ovn-bridge-mappings and configured
    prefixes.

    Returns list[dict] with keys: physnet, bridge, trunk_bridge, vlan, prefix.
    """
    desired = []
    for physnet, bridge in parse_ovn_bridge_mappings(mappings_value):
        prefix = matching_prefix(bridge, prefixes)
        if not prefix:
            continue
        trunk_bridge = trunk_bridge_from_prefix(prefix)
        if not trunk_bridge:
            continue
        vlan = vlan_from_bridge_name(bridge, prefix)
        if vlan is None:
            continue
        desired.append({
            'physnet': physnet,
            'bridge': bridge,
            'trunk_bridge': trunk_bridge,
            'vlan': vlan,
            'prefix': prefix,
        })
    return desired


class SegmentBridgeExtension(extension_manager.OVNAgentExtension):
    """OVN agent extension for segment bridge management."""

    @property
    def name(self):
        return 'OVN Segment Bridge Extension'

    def initialize(self, *args):
        LOG.info('Initializing %s extension', EXT_NAME)

    def start(self):
        LOG.info('Starting %s extension', EXT_NAME)

    @property
    def ovs_idl_events(self):
        return []

    @property
    def nb_idl_tables(self):
        return []

    @property
    def nb_idl_events(self):
        return []

    @property
    def sb_idl_tables(self):
        return []

    @property
    def sb_idl_events(self):
        return []
