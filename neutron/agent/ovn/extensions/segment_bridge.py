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
import threading
from dataclasses import dataclass

from oslo_log import log as logging
from ovsdbapp.backend.ovs_idl import event as row_event

from neutron.agent.ovn.extensions import extension_manager

LOG = logging.getLogger(__name__)

EXT_NAME = 'segment_bridge'
OVN_BRIDGE_MAPPINGS_KEY = 'ovn-bridge-mappings'


@dataclass(frozen=True, order=True)
class SegmentBridge:
    physnet: str
    bridge: str
    trunk_bridge: str
    vlan: int


def parse_ovn_bridge_mappings(mappings_value):
    """Parse ovn-bridge-mappings into list[(physnet, bridge)]."""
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
    """Return prefixes sorted longest-first, dropping empty values."""
    return sorted([p for p in (prefixes or []) if p],
                  key=len, reverse=True)


def matching_prefix(bridge_name, prefixes):
    """Return best matching prefix for bridge_name, or None."""
    for prefix in ordered_prefixes(prefixes):
        if bridge_name.startswith(prefix):
            return prefix
    return None


def trunk_bridge_from_prefix(prefix):
    """Derive trunk bridge from segment prefix.

    Example:
      'br-ex-' -> 'br-ex'
    """
    if not prefix or not prefix.endswith('-'):
        return None
    return prefix[:-1]


def vlan_from_bridge_name(bridge_name, prefix):
    """Extract VLAN ID from '<prefix><vlan>' bridge name."""
    if not bridge_name.startswith(prefix):
        return None
    suffix = bridge_name[len(prefix):]
    if not re.fullmatch(r'\d+', suffix or ''):
        return None
    vlan = int(suffix)
    if vlan < 1 or vlan > 4094:
        return None
    return vlan


def desired_segment_bridges_from_mappings(mappings_value, prefixes):
    """Return desired set[SegmentBridge] from ovn-bridge-mappings."""
    desired = set()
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

        desired.add(SegmentBridge(
            physnet=physnet,
            bridge=bridge,
            trunk_bridge=trunk_bridge,
            vlan=vlan,
        ))

    return desired


class OvsBridgeMappingsUpdatedEvent(row_event.RowEvent):
    """Trigger reconcile when ovn-bridge-mappings changes."""

    def __init__(self, ovn_agent):
        self.ovn_agent = ovn_agent
        events = (self.ROW_CREATE, self.ROW_UPDATE)
        super().__init__(events, 'Open_vSwitch', None)
        self.event_name = self.__class__.__name__

    @property
    def extension(self):
        return self.ovn_agent[EXT_NAME]

    @staticmethod
    def _mappings_value(row):
        try:
            return row.external_ids.get(OVN_BRIDGE_MAPPINGS_KEY, '')
        except (AttributeError, KeyError):
            return ''

    def match_fn(self, event, row, old):
        new_val = self._mappings_value(row)
        old_val = self._mappings_value(old)
        return new_val != old_val

    def run(self, event, row, old):
        LOG.info('Detected %s change; reconciling segment bridges',
                 OVN_BRIDGE_MAPPINGS_KEY)
        self.extension.reconcile()


class SegmentBridgeExtension(extension_manager.OVNAgentExtension):
    """OVN agent extension for segment bridge management."""

    def __init__(self):
        super().__init__()
        self._lock = threading.Lock()

    @property
    def name(self):
        return 'OVN Segment Bridge Extension'

    def initialize(self, *args):
        LOG.info('Initializing %s extension', EXT_NAME)

    def start(self):
        LOG.info('Starting %s extension', EXT_NAME)
        self.reconcile()

    @property
    def ovs_idl_events(self):
        return [OvsBridgeMappingsUpdatedEvent]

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

    def _configured_prefixes(self):
        return self.agent_api.conf.ovn.segment_bridge_prefixes

    @staticmethod
    def _read_ovn_bridge_mappings(agent):
        ovs_table = agent.ovs_idl.db_get('Open_vSwitch', '.',
                                         'external_ids').execute()
        return ovs_table.get(OVN_BRIDGE_MAPPINGS_KEY, '')

    def _desired_segment_bridges(self):
        mappings_value = self._read_ovn_bridge_mappings(self.agent_api)
        return desired_segment_bridges_from_mappings(
            mappings_value, self._configured_prefixes())

    def _actual_segment_bridges(self):
        # Placeholder until commit 6/7 wires OVS state inspection.
        return set()

    def reconcile(self):
        with self._lock:
            desired = self._desired_segment_bridges()
            actual = self._actual_segment_bridges()

            to_add = desired - actual
            to_del = actual - desired

            LOG.info('Segment bridge reconcile: desired=%d actual=%d '
                     'to_add=%d to_del=%d',
                     len(desired), len(actual), len(to_add), len(to_del))

            for item in sorted(to_add):
                LOG.info('Segment bridge planned add: %s', item)

            for item in sorted(to_del):
                LOG.info('Segment bridge planned del: %s', item)
