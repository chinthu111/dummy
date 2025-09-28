import asyncio
import pycore
from common.ct import REGISTRATION_TIMEOUT_MS, NAMESPACE_ASSET
from common.utils import info, error
from common.gql import WriteNewItem  # we’ll create this
import uuid

async def main():
    cc_core = pycore.setup()
    participant_name = "item_publisher"

    read_interests = {NAMESPACE_ASSET: []}
    write_interests = {NAMESPACE_ASSET: []}
    listen_interests = {NAMESPACE_ASSET: []}
    participant_options = {}

    part_meta = pycore.IsdParticipantMetadata(
        cc_core,
        participant_name,
        read_interests,
        write_interests,
        listen_interests,
        participant_options
    )

    req_id = cc_core.new_uuid()

    try:
        participant = cc_core.register(req_id, part_meta, REGISTRATION_TIMEOUT_MS)
        info(cc_core, " Registered item publisher.")
    except Exception as e:
        error(cc_core, f" Failed to register: {e}")
        return

    count = 0

    while True:
        item_name = f"item-{uuid.uuid4().hex[:6]}"
        item_type = "dummy"

        write_op = WriteNewItem(item_name, item_type)
        operation, op_params = write_op.to_gql()

        qos = pycore.qos.new()
        qos.set_durability_volatile()

        write_req_id = cc_core.new_uuid()
        result = participant.write(
            cc_core, write_req_id, NAMESPACE_ASSET, operation, qos, op_params, 2000
        )

        res = result.responses()[0]
        if res.ok:
            count += 1
            info(cc_core, f" Published item #{count}: {item_name}")
        else:
            error(cc_core, f" Failed to publish item: {res.err_msg}")

        await asyncio.sleep(5)  # Publish every 5 seconds

if __name__ == "__main__":
    asyncio.run(main())
